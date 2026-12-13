import ast
import json
import math
import os
import platform
import random
import re
import shutil
import sys
import threading
import time

KARAT_SURUM = "v10.0.0-olgun"
KARAT_STANDART = "KARAT-v10"

BLOK_ACILIS_DESENI = re.compile(
    r"^(?:dene|bak\b.*\bise|don\b.*\byap|dongu\b.*\byap|suresince\b.*\byap|"
    r"her\b.*\byap|olay\b|fonksiyon\b|sinif\b|sahne\b|sayfa\b)\b"
)


# ==============================================================================
# 1. HATA VE KONTROL SINYALLERI
# ==============================================================================
class KaratHatasi(Exception):
    pass


class DonusDegeri(Exception):
    def __init__(self, deger):
        self.deger = deger


class DurSinyali(Exception):
    pass


class DevamSinyali(Exception):
    pass


class SahneAtlama(Exception):
    def __init__(self, hedef):
        self.hedef = hedef


# ==============================================================================
# 2. BELLEK YONETIMI
# ==============================================================================
class Bellek:
    def __init__(self):
        self.degerler = {}
        self.kalicilar = set()

    def var_mi(self, ad):
        return ad in self.degerler

    def al(self, ad, no=0):
        if ad in self.degerler:
            return self.degerler[ad]
        raise KaratHatasi(f"Satir {no}: '{ad}' hafizada yok.")

    def tut(self, ad, deger, no=0):
        if ad in self.kalicilar:
            raise KaratHatasi(f"Satir {no}: '{ad}' kalici, degistirilemez.")
        self.degerler[ad] = deger

    def kalici_tut(self, ad, deger, no=0):
        if ad in self.degerler and ad not in self.kalicilar:
            raise KaratHatasi(f"Satir {no}: '{ad}' zaten degisken, kalici yapilamaz.")
        self.degerler[ad] = deger
        self.kalicilar.add(ad)

    def guncelle(self, ad, deger, no=0):
        if ad in self.kalicilar:
            raise KaratHatasi(f"Satir {no}: '{ad}' kalici, uzerine yazilamaz.")
        if ad not in self.degerler:
            raise KaratHatasi(f"Satir {no}: '{ad}' hafizada yok.")
        self.degerler[ad] = deger

    def birak(self, ad, no=0):
        if ad in self.kalicilar:
            raise KaratHatasi(f"Satir {no}: '{ad}' kalici, silinemez.")
        if ad not in self.degerler:
            raise KaratHatasi(f"Satir {no}: '{ad}' zaten hafizada degil.")
        del self.degerler[ad]

    def kopyala(self):
        return self.degerler.copy(), self.kalicilar.copy()

    def yukle(self, durum):
        self.degerler, self.kalicilar = durum


# ==============================================================================
# 3. V4 NESNE MODELI
# ==============================================================================
class _V4Nesne:
    def __init__(self, sinif_adi, alanlar=None):
        self.__sinif__ = sinif_adi
        self.__alanlar__ = dict(alanlar) if alanlar else {}

    def al(self, anahtar, satir_no=0):
        if anahtar in self.__alanlar__:
            return self.__alanlar__[anahtar]
        raise KaratHatasi(
            f"Satir {satir_no}: '{self.__sinif__}' nesnesinde '{anahtar}' alani bulunamadi."
        )

    def ata(self, anahtar, deger):
        self.__alanlar__[anahtar] = deger

    def __repr__(self):
        return f"<{self.__sinif__} {self.__alanlar__}>"


# ==============================================================================
# 4. CEKIRDEK KARAT MOTORU (V1 - V4)
# ==============================================================================
class KaratMotoru:
    def __init__(self, dizin=None):
        self.bellek = Bellek()
        self.olaylar = {}
        self.sahneler = {}
        self.dahil = set()
        self._v4_siniflar = {}
        self._v4_aktif_nesne = None
        self.dizin = dizin or os.getcwd()
        self.tampon = None
        self.yerlesik = {
            "al", "rastgele", "bekle", "temizle", "yazi", "sayi", "uzunluk",
            "hafizada_mi", "hafizadakiler", "ekle", "cikar", "sil",
            "anahtarlar", "degerler", "iceriyor_mu", "bol", "birlestir",
            "buyuk", "kucuk", "degistir", "icinde_bul", "kok", "us",
            "yuvarla", "yeni_nesne", "ozellik_al", "ozellik_yaz",
            "sirala", "ters_cevir", "parca", "json_oku", "json_yaz",
            "dosya_yaz", "dosya_oku", "dosya_ekle",
        }

    def ayristir(self, metin):
        try:
            return ast.literal_eval(metin.strip())
        except Exception:
            return metin.strip()

    def parantez_sonu(self, metin, bas, no, ad):
        d = ko = s = 0
        t = None
        esc = False
        for i in range(bas, len(metin)):
            c = metin[i]
            if t:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == t:
                    t = None
            else:
                if c in ('"', "'"):
                    t = c
                elif c == "(":
                    d += 1
                elif c == ")":
                    d -= 1
                    if d == 0 and ko == 0 and s == 0:
                        return i
                elif c == "[":
                    ko += 1
                elif c == "]":
                    ko -= 1
                elif c == "{":
                    s += 1
                elif c == "}":
                    s -= 1
        raise KaratHatasi(f"Satir {no}: '{ad}' parantezi kapanmamis.")

    def arg_ayir(self, ifd):
        out = []
        cur = ""
        d = k = s = 0
        t = None
        esc = False
        for c in ifd:
            if t:
                cur += c
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == t:
                    t = None
            else:
                if c in ('"', "'"):
                    t = c
                    cur += c
                elif c == "(":
                    d += 1
                    cur += c
                elif c == ")":
                    d -= 1
                    cur += c
                elif c == "[":
                    k += 1
                    cur += c
                elif c == "]":
                    k -= 1
                    cur += c
                elif c == "{":
                    s += 1
                    cur += c
                elif c == "}":
                    s -= 1
                    cur += c
                elif c == "," and d == 0 and k == 0 and s == 0:
                    out.append(cur.strip())
                    cur = ""
                else:
                    cur += c
        if cur.strip():
            out.append(cur.strip())
        return out

    def yerlesik_calistir(self, ad, args, no):
        if ad == "al":
            return self.ayristir(input(str(args[0]) if args else ""))
        if ad == "rastgele":
            return random.randint(int(args[0]), int(args[1]))
        if ad == "bekle":
            time.sleep(float(args[0]))
            return None
        if ad == "temizle":
            os.system("cls" if os.name == "nt" else "clear")
            return None
        if ad == "yazi":
            return str(args[0]) if args else ""
        if ad == "sayi":
            v = float(args[0])
            return int(v) if v.is_integer() else v
        if ad == "uzunluk":
            return len(args[0])
        if ad == "hafizada_mi":
            return str(args[0]) in self.bellek.degerler
        if ad == "hafizadakiler":
            return list(self.bellek.degerler.keys())
        if ad == "ekle":
            args[0].append(args[1])
            return args[0]
        if ad == "cikar":
            return args[0].pop()
        if ad == "anahtarlar":
            if not args or not isinstance(args[0], dict):
                raise KaratHatasi(f"Satir {no}: 'anahtarlar(sozluk)' sozluk bekler.")
            return list(args[0].keys())
        if ad == "degerler":
            if not args or not isinstance(args[0], dict):
                raise KaratHatasi(f"Satir {no}: 'degerler(sozluk)' sozluk bekler.")
            return list(args[0].values())
        if ad == "iceriyor_mu":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {no}: 'iceriyor_mu(yapi, aranan)' 2 parametre bekler.")
            return args[1] in args[0]
        if ad == "dosya_yaz":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {no}: 'dosya_yaz(dosya, icerik)' 2 parametre bekler.")
            yol = os.path.join(self.dizin, str(args[0]))
            with open(yol, "w", encoding="utf-8") as f:
                f.write(str(args[1]))
            return True
        if ad == "dosya_oku":
            if len(args) != 1:
                raise KaratHatasi(f"Satir {no}: 'dosya_oku(dosya)' 1 parametre bekler.")
            yol = os.path.join(self.dizin, str(args[0]))
            if not os.path.exists(yol):
                raise KaratHatasi(f"Satir {no}: '{args[0]}' dosyasi bulunamadi.")
            with open(yol, "r", encoding="utf-8") as f:
                return f.read()
        if ad == "dosya_ekle":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {no}: 'dosya_ekle(dosya, icerik)' 2 parametre bekler.")
            yol = os.path.join(self.dizin, str(args[0]))
            with open(yol, "a", encoding="utf-8") as f:
                f.write(str(args[1]))
            return True
        if ad == "sil":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {no}: 'sil(yapi, anahtar)' 2 parametre bekler.")
            if isinstance(args[0], dict):
                if args[1] not in args[0]:
                    raise KaratHatasi(f"Satir {no}: '{args[1]}' sozlukte yok.")
                return args[0].pop(args[1])
            if isinstance(args[0], list):
                idx = int(args[1])
                if idx < 0 or idx >= len(args[0]):
                    raise KaratHatasi(f"Satir {no}: Liste indeksi '{idx}' gecersiz.")
                return args[0].pop(idx)
            raise KaratHatasi(f"Satir {no}: 'sil' sadece liste veya sozluk ile calisir.")
        if ad == "bol":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {no}: 'bol(metin, ayirac)' 2 parametre bekler.")
            return str(args[0]).split(str(args[1]))
        if ad == "birlestir":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {no}: 'birlestir(liste, ayirac)' 2 parametre bekler.")
            return str(args[1]).join(str(x) for x in args[0])
        if ad == "buyuk":
            if len(args) != 1:
                raise KaratHatasi(f"Satir {no}: 'buyuk(metin)' 1 parametre bekler.")
            return str(args[0]).upper()
        if ad == "kucuk":
            if len(args) != 1:
                raise KaratHatasi(f"Satir {no}: 'kucuk(metin)' 1 parametre bekler.")
            return str(args[0]).lower()
        if ad == "sirala":
            if len(args) != 1 or not isinstance(args[0], list):
                raise KaratHatasi(f"Satir {no}: 'sirala(liste)' bir liste bekler.")
            return sorted(args[0])
        if ad == "ters_cevir":
            if len(args) != 1 or not isinstance(args[0], list):
                raise KaratHatasi(f"Satir {no}: 'ters_cevir(liste)' bir liste bekler.")
            return list(reversed(args[0]))
        if ad == "parca":
            if len(args) != 3:
                raise KaratHatasi(f"Satir {no}: 'parca(yapi, baslangic, bitis)' 3 parametre bekler.")
            return args[0][int(args[1]) : int(args[2])]
        if ad == "json_oku":
            if len(args) != 1:
                raise KaratHatasi(f"Satir {no}: 'json_oku(dosya)' 1 parametre bekler.")
            yol = os.path.join(self.dizin, str(args[0]))
            with open(yol, "r", encoding="utf-8") as f:
                return json.load(f)
        if ad == "json_yaz":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {no}: 'json_yaz(dosya, veri)' 2 parametre bekler.")
            yol = os.path.join(self.dizin, str(args[0]))
            with open(yol, "w", encoding="utf-8") as f:
                json.dump(args[1], f, ensure_ascii=False, indent=2)
            return True
        if ad == "degistir":
            if len(args) != 3:
                raise KaratHatasi(f"Satir {no}: 'degistir(metin, eski, yeni)' 3 parametre bekler.")
            return str(args[0]).replace(str(args[1]), str(args[2]))
        if ad == "icinde_bul":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {no}: 'icinde_bul(metin, aranan)' 2 parametre bekler.")
            return str(args[1]) in str(args[0])
        if ad == "kok":
            if len(args) != 1:
                raise KaratHatasi(f"Satir {no}: 'kok(sayi)' 1 parametre bekler.")
            return math.sqrt(float(args[0]))
        if ad == "us":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {no}: 'us(taban, kuvvet)' 2 parametre bekler.")
            return float(args[0]) ** float(args[1])
        if ad == "yuvarla":
            if len(args) not in (1, 2):
                raise KaratHatasi(f"Satir {no}: 'yuvarla(sayi, [basamak])' 1 veya 2 parametre bekler.")
            return round(float(args[0])) if len(args) == 1 else round(float(args[0]), int(args[1]))
        if ad == "yeni_nesne":
            return dict(args[0]) if len(args) == 1 and isinstance(args[0], dict) else {}
        if ad == "ozellik_al":
            if len(args) not in (2, 3) or not isinstance(args[0], dict):
                raise KaratHatasi(f"Satir {no}: 'ozellik_al(nesne, anahtar, [varsayilan])' gecersiz.")
            return args[0].get(args[1], args[2] if len(args) == 3 else None)
        if ad == "ozellik_yaz":
            if len(args) != 3 or not isinstance(args[0], dict):
                raise KaratHatasi(f"Satir {no}: 'ozellik_yaz(nesne, anahtar, deger)' 3 parametre bekler.")
            args[0][args[1]] = args[2]
            return args[0]
        raise KaratHatasi(f"Satir {no}: Bilinmeyen fonksiyon '{ad}'.")

    def cagrilari_coz(self, ifd, no):
        ifd = ifd.strip()
        if not ifd:
            return None
        for ad in list(self.yerlesik) + list(self.olaylar.keys()):
            while True:
                m = re.search(rf"\b{re.escape(ad)}\s*\(", ifd)
                if not m:
                    break
                b = m.end() - 1
                s = self.parantez_sonu(ifd, b, no, ad)
                ham = ifd[b + 1 : s].strip()
                args = [self.degerlendir(x, no) for x in (self.arg_ayir(ham) if ham else [])]
                res = (
                    self.yerlesik_calistir(ad, args, no)
                    if ad in self.yerlesik
                    else self.olay_calistir(ad, args, no)
                )
                ifd = ifd[: m.start()] + repr(res) + ifd[s + 1 :]
        return ifd

    def degerlendir(self, ifd, no=0):
        coz = self.cagrilari_coz(ifd, no)
        if coz is None:
            return None
        ayrik = {
            "tut", "kalici", "birak", "olay", "fonksiyon", "sinif", "yeni",
            "dondur", "bak", "ise", "yoksa", "don", "dongu", "kadar",
            "suresince", "yap", "sahne", "sayfa", "gec", "dahil_et",
            "ver", "bitir", "ve", "veya", "degil", "dogru", "yanlis",
        }
        parcalar = re.split(r'("[^"]*"|\'[^\']*\')', coz)
        for i, p in enumerate(parcalar):
            if not (p.startswith('"') or p.startswith("'")):
                def _alan_coz(m):
                    n_ad, a_ad = m.group(1), m.group(2)
                    if n_ad in self.bellek.degerler:
                        obj = self.bellek.degerler[n_ad]
                        if isinstance(obj, _V4Nesne):
                            return repr(obj.al(a_ad, no))
                    return m.group(0)

                p = re.sub(r"\b([a-zA-Z_]\w*)\.([a-zA-Z_]\w*)\b", _alan_coz, p)
                for ad, val in sorted(
                    self.bellek.degerler.items(), key=lambda kv: len(kv[0]), reverse=True
                ):
                    if ad not in ayrik and not isinstance(val, _V4Nesne):
                        p = re.sub(rf"\b{re.escape(ad)}\b", repr(val), p)
                parcalar[i] = p
        py = re.sub(r"\bve\b", "and", "".join(parcalar))
        py = re.sub(r"\bveya\b", "or", py)
        py = re.sub(r"\bdegil\b", "not", py)
        py = re.sub(r"\bdogru\b", "True", py)
        py = re.sub(r"\byanlis\b", "False", py)
        try:
            return eval(py, {"__builtins__": {}}, {})
        except Exception as e:
            raise KaratHatasi(f"Satir {no}: Ifade hatasi ({e}).")

    def olay_calistir(self, ad, args, no):
        fn = self.olaylar[ad]
        if len(args) != len(fn["p"]):
            raise KaratHatasi(f"Satir {no}: '{ad}' {len(fn['p'])} parametre bekler.")
        eski = self.bellek.kopyala()
        for k, v in zip(fn["p"], args):
            self.bellek.tut(k, v, no)
        try:
            _v3_calistir_sarmal(self, fn["g"])
        except DonusDegeri as d:
            self.bellek.yukle(eski)
            return d.deger
        self.bellek.yukle(eski)
        return None

    def sahne_calistir(self, ad, no):
        if ad not in self.sahneler:
            raise KaratHatasi(f"Satir {no}: '{ad}' sahnesi yok.")
        print(f"[Sahne: {ad}]")
        while True:
            try:
                _v3_calistir_sarmal(self, self.sahneler[ad])
                break
            except SahneAtlama as h:
                ad = h.hedef
                print(f"[Sahne: {ad}]")

    def satirlari_temizle(self, satirlar):
        if isinstance(satirlar, str):
            satirlar = satirlar.splitlines()
        out = []
        for no, s in enumerate(satirlar, 1):
            t = "".join(
                p.split("--", 1)[0] if not (p.startswith('"') or p.startswith("'")) else p
                for p in re.split(r'("[^"]*"|\'[^\']*\')', s)
            ).strip()
            if t:
                out.append((no, t))
        return out

    def blok_bul(self, satirlar, bas):
        d = 0
        for i in range(bas, len(satirlar)):
            _, s = satirlar[i]
            if BLOK_ACILIS_DESENI.match(s):
                d += 1
            elif s == "bitir":
                d -= 1
                if d == 0:
                    return i
        raise KaratHatasi(f"Satir {satirlar[bas][0]}: 'bitir' eksik.")

    def calistir(self, satirlar):
        if isinstance(satirlar, str):
            satirlar = self.satirlari_temizle(satirlar)
        i = 0
        while i < len(satirlar):
            no, s = satirlar[i]

            islendi_v4, yeni_i_v4 = _v4_nesne_isle(self, satirlar, i)
            if islendi_v4:
                i = yeni_i_v4
                continue

            islendi_v3, yeni_i_v3 = _v3_satir_isle(self, satirlar, i)
            if islendi_v3:
                i = yeni_i_v3
                continue

            if m := re.match(r"^dahil_et\s+(.+)$", s):
                p = os.path.join(self.dizin, str(self.degerlendir(m.group(1), no)))
                ap = os.path.abspath(p)
                if ap not in self.dahil:
                    self.dahil.add(ap)
                    od = self.dizin
                    self.dizin = os.path.dirname(ap)
                    try:
                        with open(ap, "r", encoding="utf-8") as f:
                            self.calistir(self.satirlari_temizle(f.readlines()))
                    finally:
                        self.dizin = od
                i += 1
            elif m := re.match(r"^kalici\s+([a-zA-Z_]\w*)\s*=\s*(.+)$", s):
                self.bellek.kalici_tut(m.group(1), self.degerlendir(m.group(2), no), no)
                i += 1
            elif m := re.match(r"^tut\s+([a-zA-Z_]\w*)\s*=\s*(.+)$", s):
                self.bellek.tut(m.group(1), self.degerlendir(m.group(2), no), no)
                i += 1
            elif m := re.match(r"^birak\s+([a-zA-Z_]\w*)$", s):
                self.bellek.birak(m.group(1), no)
                i += 1
            elif m := re.match(r"^gec\s+([a-zA-Z_]\w*)$", s):
                raise SahneAtlama(m.group(1))
            elif m := re.match(r"^olay\s+([a-zA-Z_]\w*)\s*\(([^)]*)\)\s*$", s):
                son = self.blok_bul(satirlar, i)
                self.olaylar[m.group(1)] = {
                    "p": [x.strip() for x in m.group(2).split(",") if x.strip()],
                    "g": satirlar[i + 1 : son],
                }
                i = son + 1
            elif m := re.match(r"^sahne\s+([a-zA-Z_]\w*)\s*$", s):
                son = self.blok_bul(satirlar, i)
                self.sahneler[m.group(1)] = satirlar[i + 1 : son]
                self.sahne_calistir(m.group(1), no)
                i = son + 1
            elif m := re.match(r"^sayfa\s+([a-zA-Z_]\w*)\s*$", s):
                son = self.blok_bul(satirlar, i)
                ot = self.tampon
                self.tampon = []
                try:
                    self.calistir(satirlar[i + 1 : son])
                finally:
                    html = "\n".join(self.tampon)
                    self.tampon = ot
                with open(os.path.join(self.dizin, f"{m.group(1)}.html"), "w", encoding="utf-8") as f:
                    f.write(html)
                print(f"[Sayfa olusturuldu: {m.group(1)}.html]")
                i = son + 1
            elif m := re.match(r"^dondur\s+(.+)$", s):
                raise DonusDegeri(self.degerlendir(m.group(1), no))
            elif m := re.match(r"^ver\s+(.+)$", s):
                r = self.degerlendir(m.group(1), no)
                if self.tampon is not None:
                    self.tampon.append(str(r))
                else:
                    print(r)
                i += 1
            elif re.match(r"^dene\s*$", s):
                son = self.blok_bul(satirlar, i)
                ic = satirlar[i + 1 : son]
                y_idx, y_deg, d = None, None, 0
                for j, (_, x) in enumerate(ic):
                    if BLOK_ACILIS_DESENI.match(x):
                        d += 1
                    elif x == "bitir":
                        d -= 1
                    elif d == 0 and (ym := re.match(r"^yakala(?:\s+([a-zA-Z_]\w*))?$", x)):
                        y_idx = j
                        y_deg = ym.group(1)
                        break
                try:
                    self.calistir(ic[:y_idx] if y_idx is not None else ic)
                except KaratHatasi as err:
                    if y_idx is not None:
                        if y_deg:
                            self.bellek.tut(y_deg, str(err), no)
                        self.calistir(ic[y_idx + 1 :])
                    else:
                        raise
                i = son + 1
            elif m := re.match(r"^bak\s+(.+?)\s+ise$", s):
                son = self.blok_bul(satirlar, i)
                ic = satirlar[i + 1 : son]
                y_idx, d = None, 0
                for j, (_, x) in enumerate(ic):
                    if BLOK_ACILIS_DESENI.match(x):
                        d += 1
                    elif x == "bitir":
                        d -= 1
                    elif x == "yoksa" and d == 0:
                        y_idx = j
                        break
                if self.degerlendir(m.group(1), no):
                    self.calistir(ic[:y_idx] if y_idx is not None else ic)
                elif y_idx is not None:
                    self.calistir(ic[y_idx + 1 :])
                i = son + 1
            elif re.match(r"^dur$", s):
                raise DurSinyali()
            elif re.match(r"^devam$", s):
                raise DevamSinyali()
            elif m := re.match(r"^her\s+([a-zA-Z_]\w*)\s+(.+?)\s+icinde\s+yap$", s):
                deg_adi = m.group(1)
                koleksiyon = self.degerlendir(m.group(2), no)
                son = self.blok_bul(satirlar, i)
                g = satirlar[i + 1 : son]
                if isinstance(koleksiyon, dict):
                    oge_listesi = list(koleksiyon.keys())
                elif isinstance(koleksiyon, (list, tuple, str)):
                    oge_listesi = list(koleksiyon)
                else:
                    raise KaratHatasi(f"Satir {no}: 'her' dongusu gezilebilir bir yapi bekler.")
                for oge in oge_listesi:
                    self.bellek.tut(deg_adi, oge, no)
                    try:
                        self.calistir(g)
                    except DevamSinyali:
                        continue
                    except DurSinyali:
                        break
                i = son + 1
            elif m := re.match(r"^don\s+([a-zA-Z_]\w*)\s*=\s*(.+?)\s+kadar\s+(.+?)\s+yap$", s):
                b, e = int(self.degerlendir(m.group(2), no)), int(self.degerlendir(m.group(3), no))
                son = self.blok_bul(satirlar, i)
                g = satirlar[i + 1 : son]
                for v in range(b, e + 1):
                    self.bellek.tut(m.group(1), v, no)
                    try:
                        self.calistir(g)
                    except DevamSinyali:
                        continue
                    except DurSinyali:
                        break
                i = son + 1
            elif m := re.match(r"^suresince\s+(.+?)\s+yap$", s):
                son = self.blok_bul(satirlar, i)
                g = satirlar[i + 1 : son]
                while self.degerlendir(m.group(1), no):
                    try:
                        self.calistir(g)
                    except DevamSinyali:
                        continue
                    except DurSinyali:
                        break
                i = son + 1
            elif m := re.match(r"^([a-zA-Z_]\w*)\s*\[(.+?)\]\s*=\s*(.+)$", s):
                _ad = m.group(1)
                _anahtar = self.degerlendir(m.group(2), no)
                _deger = self.degerlendir(m.group(3), no)
                if _ad in self.bellek.kalicilar:
                    raise KaratHatasi(f"Satir {no}: '{_ad}' kalici, degistirilemez.")
                if _ad not in self.bellek.degerler:
                    raise KaratHatasi(f"Satir {no}: '{_ad}' hafizada yok.")
                _hedef = self.bellek.degerler[_ad]
                if not isinstance(_hedef, (dict, list)):
                    raise KaratHatasi(f"Satir {no}: '{_ad}' dizi veya sozluk degil.")
                _hedef[_anahtar] = _deger
                i += 1
            elif m := re.match(r"^([a-zA-Z_]\w*)\s*=\s*(.+)$", s):
                self.bellek.guncelle(m.group(1), self.degerlendir(m.group(2), no), no)
                i += 1
            elif (m := re.match(r"^([a-zA-Z_]\w*)\s*\((.*)\)$", s)) and (
                m.group(1) in self.yerlesik or m.group(1) in self.olaylar
            ):
                self.degerlendir(s, no)
                i += 1
            else:
                raise KaratHatasi(f"Satir {no}: Anlasilamayan satir -> '{s}'")


# ==============================================================================
# 5. V3 VE V4 YARDIMCI KANCALARI
# ==============================================================================
def _v3_dongu_calistir(motor, sat):
    s = sat.strip()
    m1 = re.match(r"^dongu\s+(.+?)\s+yap$", s)
    if m1:
        adet = int(motor.degerlendir(m1.group(1), 0))
        for i in range(max(0, adet)):
            motor.bellek.tut("adim", i + 1, 0)
            motor.calistir(motor.satirlari_temizle([f'ver "dongu adimi: {i + 1}"']))
        return True
    return False


def _v3_kutuphane_yukle(motor, ad):
    kok = os.path.expanduser("~/.local/share/karat")
    adaylar = [
        os.path.join(motor.dizin, f"{ad}.krt"),
        os.path.join(kok, "lib", f"{ad}.krt"),
        os.path.join(kok, "packages", f"{ad}.krt"),
    ]
    for yol in adaylar:
        if os.path.isfile(yol):
            ap = os.path.abspath(yol)
            if ap not in motor.dahil:
                motor.dahil.add(ap)
                with open(ap, "r", encoding="utf-8") as f:
                    motor.calistir(motor.satirlari_temizle(f.readlines()))
            return True
    raise KaratHatasi(f"'{ad}' kutuphanesi bulunamadi.")


def _v3_cagir(motor, ad, arg_listesi, no=0):
    ham_arglar = [a.strip() for a in arg_listesi if a.strip()]
    degerler = [motor.degerlendir(a, no) for a in ham_arglar]
    if ad in motor.yerlesik:
        return True, motor.yerlesik_calistir(ad, degerler, no)
    if ad in motor.olaylar:
        return True, motor.olay_calistir(ad, degerler, no)
    return False, None


def _v3_fonksiyon_ve_hata(motor, satirlar, bas_idx):
    no, s = satirlar[bas_idx]
    ham = s.strip()
    m_fn = re.match(r"^fonksiyon\s+([a-zA-Z_]\w*)\s*\(([^)]*)\)$", ham)
    if m_fn:
        ad = m_fn.group(1)
        parametreler = [p.strip() for p in m_fn.group(2).split(",") if p.strip()]
        son = motor.blok_bul(satirlar, bas_idx)
        govde = satirlar[bas_idx + 1 : son]
        motor.olaylar[ad] = {"p": parametreler, "g": govde}
        return True, son + 1
    return False, bas_idx


def _v3_satir_isle(motor, satirlar, idx):
    no, s = satirlar[idx]
    ham = s.strip()

    m_kut = re.match(r'^kutuphane\s+["\']([^"\']+)["\']$', ham)
    if m_kut:
        _v3_kutuphane_yukle(motor, m_kut.group(1))
        return True, idx + 1

    m_dongu = re.match(r"^dongu\s+(.+?)\s+yap$", ham)
    if m_dongu:
        adet = int(motor.degerlendir(m_dongu.group(1), no))
        son = motor.blok_bul(satirlar, idx)
        govde = satirlar[idx + 1 : son]
        for i in range(max(0, adet)):
            motor.bellek.tut("adim", i + 1, no)
            try:
                motor.calistir(govde)
            except DevamSinyali:
                continue
            except DurSinyali:
                break
        return True, son + 1

    m_her = re.match(r"^her\s+([a-zA-Z_]\w*)\s+icinde\s+(.+?)\s+yap$", ham)
    if m_her:
        deg = m_her.group(1)
        koleksiyon = motor.degerlendir(m_her.group(2), no)
        son = motor.blok_bul(satirlar, idx)
        govde = satirlar[idx + 1 : son]
        if isinstance(koleksiyon, dict):
            ogeler = list(koleksiyon.keys())
        elif isinstance(koleksiyon, (list, tuple, str)):
            ogeler = list(koleksiyon)
        else:
            raise KaratHatasi(f"Satir {no}: 'her' dongusu gezilebilir bir yapi bekler.")
        for oge in ogeler:
            motor.bellek.tut(deg, oge, no)
            try:
                motor.calistir(govde)
            except DevamSinyali:
                continue
            except DurSinyali:
                break
        return True, son + 1

    return _v3_fonksiyon_ve_hata(motor, satirlar, idx)


def _v4_nesne_isle(motor, satirlar, idx):
    no, s = satirlar[idx]
    ham = s.strip()

    m_sinif = re.match(r"^sinif\s+([a-zA-Z_]\w*)$", ham)
    if m_sinif:
        ad = m_sinif.group(1)
        son = motor.blok_bul(satirlar, idx)
        govde = satirlar[idx + 1 : son]
        motor._v4_siniflar[ad] = govde
        return True, son + 1

    m_yeni = re.match(r"^tut\s+([a-zA-Z_]\w*)\s*=\s*yeni\s+([a-zA-Z_]\w*)\s*\(([^)]*)\)$", ham)
    if m_yeni:
        deg_adi, sinif_adi, arg_str = m_yeni.group(1), m_yeni.group(2), m_yeni.group(3)
        if sinif_adi not in motor._v4_siniflar:
            raise KaratHatasi(f"Satir {no}: Bilinmeyen sinif: '{sinif_adi}'")
        nesne = _V4Nesne(sinif_adi)
        onceki_bellek = motor.bellek.kopyala()
        yedek_nesne = motor._v4_aktif_nesne
        motor._v4_aktif_nesne = nesne
        try:
            motor.calistir(motor._v4_siniflar[sinif_adi])
            for k, v in list(motor.bellek.degerler.items()):
                if k not in onceki_bellek[0] or onceki_bellek[0][k] != v:
                    nesne.ata(k, v)
        finally:
            motor.bellek.yukle(onceki_bellek)
            motor._v4_aktif_nesne = yedek_nesne

        if arg_str.strip():
            parcalar = motor.arg_ayir(arg_str)
            for i, p in enumerate(parcalar):
                if "=" in p:
                    k, v = [x.strip() for x in p.split("=", 1)]
                    nesne.ata(k, motor.degerlendir(v, no))
                else:
                    nesne.ata(f"arg{i}", motor.degerlendir(p, no))

        motor.bellek.tut(deg_adi, nesne, no)
        return True, idx + 1

    m_alan_ata = re.match(r"^([a-zA-Z_]\w*)\.([a-zA-Z_]\w*)\s*=\s*(.+)$", ham)
    if m_alan_ata and motor.bellek.var_mi(m_alan_ata.group(1)):
        hedef = motor.bellek.al(m_alan_ata.group(1), no)
        if isinstance(hedef, _V4Nesne):
            hedef.ata(m_alan_ata.group(2), motor.degerlendir(m_alan_ata.group(3), no))
            return True, idx + 1

    return False, idx


def _v3_calistir_sarmal(motor, satirlar):
    if isinstance(satirlar, str):
        satirlar = motor.satirlari_temizle(satirlar.splitlines())
    elif not isinstance(satirlar, list):
        satirlar = motor.satirlari_temizle(satirlar)
    motor.calistir(satirlar)


# ==============================================================================
# 6. V5 - V10 EKOSISTEM VE ANALIZ MODULLERI
# ==============================================================================
def _v5_paket_listele():
    lib_yolu = os.path.expanduser("~/.local/share/karat/lib")
    pkg_yolu = os.path.expanduser("~/.local/share/karat/packages")
    bulunan = []
    for yol in (lib_yolu, pkg_yolu):
        if os.path.isdir(yol):
            for ad in sorted(os.listdir(yol)):
                if ad.endswith(".krt"):
                    bulunan.append(ad[:-4])
    return bulunan


def _v5_proje_hazirla(hedef_klasor="."):
    for alt in ("core", "stdlib", "packages", "tools", "tests", "examples"):
        os.makedirs(os.path.join(hedef_klasor, alt), exist_ok=True)
    return hedef_klasor


def _v6_tokenlestir(kaynak):
    desen = re.compile(
        r"\s*(?:"
        r"(?P<SAYI>\d+(?:\.\d+)?)"
        r"|(?P<METIN>\"[^\"]*\"|'[^']*')"
        r"|(?P<AD>[a-zA-Z_çğıöşüÇĞİÖŞÜ]\w*)"
        r"|(?P<SEMBOL>==|!=|<=|>=|[+\-*/=(),:\[\]{}.])"
        r")"
    )
    tokenler = []
    for eslesme in desen.finditer(kaynak):
        tur = eslesme.lastgroup
        if tur:
            tokenler.append((tur, eslesme.group(tur)))
    return tokenler


def _v8_gorevleri_calistir(islevler, zaman_asimi=None):
    baslangic = time.perf_counter()
    sonuclar = [None] * len(islevler)
    hatalar = [None] * len(islevler)
    threadler = []

    def _sarmala(i, fn):
        try:
            sonuclar[i] = fn()
        except Exception as exc:
            hatalar[i] = exc

    for idx, fn in enumerate(islevler):
        t = threading.Thread(target=_sarmala, args=(idx, fn), daemon=True)
        threadler.append(t)
        t.start()

    for t in threadler:
        t.join(timeout=zaman_asimi)

    gecen_ms = round((time.perf_counter() - baslangic) * 1000, 3)
    return {
        "tamamlanan": sum(1 for t in threadler if not t.is_alive()),
        "toplam": len(islevler),
        "sure_ms": gecen_ms,
        "sonuclar": sonuclar,
        "hatalar": [str(h) if h else None for h in hatalar],
    }


def _v9_istatistik(sayilar):
    if not sayilar:
        return {"adet": 0, "toplam": 0, "ortalama": 0.0, "varyans": 0.0}
    adet = len(sayilar)
    toplam = sum(sayilar)
    ort = toplam / adet
    varyans = sum((x - ort) ** 2 for x in sayilar) / adet
    return {
        "adet": adet,
        "toplam": toplam,
        "ortalama": round(ort, 6),
        "varyans": round(varyans, 6),
    }


def _v9_nokta_carpim(a, b):
    if len(a) != len(b):
        raise KaratHatasi("Vektor boyutlari eslesmiyor.", 0)
    return sum(float(x) * float(y) for x, y in zip(a, b))


def _v9_yapay_noron(girdiler, agirliklar, sapma=0.0):
    z = _v9_nokta_carpim(girdiler, agirliklar) + float(sapma)
    if z >= 0:
        aktivasyon = 1.0 / (1.0 + math.exp(-z))
    else:
        ez = math.exp(z)
        aktivasyon = ez / (1.0 + ez)
    return {"z": round(z, 6), "cikti": round(aktivasyon, 6)}


def _v10_standart_bilgi():
    return {
        "surum": KARAT_SURUM,
        "standart": KARAT_STANDART,
        "platform": platform.system(),
        "python": platform.python_version(),
        "kok_dizin": os.path.expanduser("~/.local/share/karat"),
    }


def _v10_butunluk_raporu(motor_modulu=None):
    kok = os.path.expanduser("~/.local/share/karat")
    lib_dizin = os.path.join(kok, "lib")
    kutuphaneler = sorted(
        f[:-4] for f in os.listdir(lib_dizin) if os.path.isdir(lib_dizin) and f.endswith(".krt")
    )
    gereken_kancalar = [
        "_v3_satir_isle",
        "_v3_cagir",
        "_v3_calistir_sarmal",
        "_v4_nesne_isle",
        "_v5_paket_listele",
        "_v6_tokenlestir",
        "_v8_gorevleri_calistir",
        "_v9_istatistik",
    ]
    eksik_kancalar = []
    if motor_modulu is not None:
        eksik_kancalar = [k for k in gereken_kancalar if not hasattr(motor_modulu, k)]

    return {
        "standart": KARAT_STANDART,
        "kutuphane_sayisi": len(kutuphaneler),
        "kutuphaneler": kutuphaneler,
        "eksik_kancalar": eksik_kancalar,
        "tamam_mi": len(eksik_kancalar) == 0,
    }


# ==============================================================================
# 7. COK SATIRLI KABUK (REPL) VE DOSYA GIRIS NOKTASI
# ==============================================================================
def _blok_derinlik_farki(satir):
    s = satir.strip()
    if not s or s.startswith("#"):
        return 0
    if BLOK_ACILIS_DESENI.match(s):
        return 1
    if s == "bitir":
        return -1
    return 0


def main():
    if len(sys.argv) < 2:
        print(f"Karat {KARAT_SURUM} Kabuk ('cikis' ile cik, blok iptali icin 'iptal')")
        m = KaratMotoru()
        tampon = []
        derinlik = 0
        while True:
            try:
                istem = "karat> " if derinlik == 0 else "...    "
                l = input(istem).strip()
                if not l:
                    continue
                if derinlik == 0 and l == "cikis":
                    break
                if l == "iptal":
                    tampon.clear()
                    derinlik = 0
                    print("Blok iptal edildi.")
                    continue
                tampon.append(l)
                derinlik = max(0, derinlik + _blok_derinlik_farki(l))
                if derinlik == 0:
                    blok_kodu = "\n".join(tampon)
                    tampon.clear()
                    _v3_calistir_sarmal(m, blok_kodu)
            except KeyboardInterrupt:
                print()
                tampon.clear()
                derinlik = 0
            except EOFError:
                print()
                break
            except KaratHatasi as h:
                print("Karat Hatasi ->", h)
                tampon.clear()
                derinlik = 0
        return

    try:
        m = KaratMotoru()
        p = os.path.abspath(sys.argv[1])
        m.dizin = os.path.dirname(p)
        with open(p, "r", encoding="utf-8") as f:
            _v3_calistir_sarmal(m, f.read())
    except KaratHatasi as h:
        print("Karat Hatasi ->", h)
        sys.exit(1)


if __name__ == "__main__":
    main()
