import ast
import os
import random
import re
import sys
import time


class KaratHatasi(Exception):
    pass


class DonusDegeri(Exception):
    def __init__(self, deger):
        self.deger = deger


class SahneAtlama(Exception):
    def __init__(self, hedef_sahne):
        self.hedef_sahne = hedef_sahne


class Bellek:
    def __init__(self):
        self.degerler = {}
        self.kalicilar = set()

    def tut(self, ad, deger, satir_no):
        if ad in self.kalicilar:
            raise KaratHatasi(f"Satir {satir_no}: '{ad}' kalici bir deger, degistirilemez.")
        self.degerler[ad] = deger

    def kalici_tut(self, ad, deger, satir_no):
        if ad in self.degerler and ad not in self.kalicilar:
            raise KaratHatasi(f"Satir {satir_no}: '{ad}' zaten normal degisken olarak var, kalici yapilamaz.")
        self.degerler[ad] = deger
        self.kalicilar.add(ad)

    def guncelle(self, ad, deger, satir_no):
        if ad in self.kalicilar:
            raise KaratHatasi(f"Satir {satir_no}: '{ad}' kalici bir deger, uzerine yazilamaz.")
        if ad not in self.degerler:
            raise KaratHatasi(f"Satir {satir_no}: '{ad}' hafizada bulunamadi. Once 'tut {ad} = ...' ile olustur.")
        self.degerler[ad] = deger

    def birak(self, ad, satir_no):
        if ad in self.kalicilar:
            raise KaratHatasi(f"Satir {satir_no}: '{ad}' kalici bir deger, 'birak' ile silinemez.")
        if ad not in self.degerler:
            raise KaratHatasi(f"Satir {satir_no}: '{ad}' zaten hafizada degil veya birakilmis.")
        del self.degerler[ad]

    def oku(self, ad, satir_no):
        if ad not in self.degerler:
            raise KaratHatasi(f"Satir {satir_no}: '{ad}' hafizada yok (veya 'birak' ile serbest birakildi).")
        return self.degerler[ad]

    def anlik_kopya(self):
        return self.degerler.copy(), self.kalicilar.copy()

    def geri_yukle(self, durum):
        self.degerler, self.kalicilar = durum


class KaratMotoru:
    def __init__(self, calisma_dizini=None):
        self.bellek = Bellek()
        self.olaylar = {}
        self.sahneler = {}
        self.calisma_dizini = calisma_dizini or os.getcwd()
        self.sayfa_tamponu = None
        self.yerlesik_adlar = {
            "al",
            "rastgele",
            "bekle",
            "temizle",
            "yazi",
            "sayi",
            "uzunluk",
            "hafizada_mi",
            "ekle",
            "cikar",
        }

    def degeri_ayristir(self, metin):
        metin = metin.strip()
        try:
            return ast.literal_eval(metin)
        except Exception:
            return metin

    def kapanis_parantezi_bul(self, metin, acilis_idx, satir_no, baglam):
        derinlik = 0
        tirnak = None
        kacis = False
        for i in range(acilis_idx, len(metin)):
            ch = metin[i]
            if tirnak:
                if kacis:
                    kacis = False
                elif ch == "\\":
                    kacis = True
                elif ch == tirnak:
                    tirnak = None
            else:
                if ch in ('"', "'"):
                    tirnak = ch
                elif ch == "(":
                    derinlik += 1
                elif ch == ")":
                    derinlik -= 1
                    if derinlik == 0:
                        return i
        raise KaratHatasi(f"Satir {satir_no}: '{baglam}' cagirisi icin kapanmayan parantez var.")

    def argumanlari_ayir(self, ifade):
        parcalar = []
        mevcut = ""
        derinlik = 0
        koseli = 0
        tirnak = None
        kacis = False

        for ch in ifade:
            if tirnak:
                mevcut += ch
                if kacis:
                    kacis = False
                elif ch == "\\":
                    kacis = True
                elif ch == tirnak:
                    tirnak = None
            else:
                if ch in ('"', "'"):
                    tirnak = ch
                    mevcut += ch
                elif ch == "(":
                    derinlik += 1
                    mevcut += ch
                elif ch == ")":
                    derinlik -= 1
                    mevcut += ch
                elif ch == "[":
                    koseli += 1
                    mevcut += ch
                elif ch == "]":
                    koseli -= 1
                    mevcut += ch
                elif ch == "," and derinlik == 0 and koseli == 0:
                    parcalar.append(mevcut.strip())
                    mevcut = ""
                else:
                    mevcut += ch

        if mevcut.strip():
            parcalar.append(mevcut.strip())
        return parcalar

    def yerlesik_calistir(self, ad, args, satir_no):
        if ad == "al":
            mesaj = str(args[0]) if args else ""
            return self.degeri_ayristir(input(mesaj))
        if ad == "rastgele":
            if len(args) != 2:
                raise KaratHatasi(f"Satir {satir_no}: 'rastgele(alt, ust)' 2 sayi bekler.")
            return random.randint(int(args[0]), int(args[1]))
        if ad == "bekle":
            if len(args) != 1:
                raise KaratHatasi(f"Satir {satir_no}: 'bekle(saniye)' 1 deger bekler.")
            time.sleep(float(args[0]))
            return None
        if ad == "temizle":
            os.system("cls" if os.name == "nt" else "clear")
            return None
        if ad == "yazi":
            return str(args[0]) if args else ""
        if ad == "sayi":
            if len(args) != 1:
                raise KaratHatasi(f"Satir {satir_no}: 'sayi(deger)' 1 deger bekler.")
            try:
                val = float(args[0])
                return int(val) if val.is_integer() else val
            except Exception:
                raise KaratHatasi(f"Satir {satir_no}: '{args[0]}' sayiya cevrilemedi.")
        if ad == "uzunluk":
            if len(args) != 1:
                raise KaratHatasi(f"Satir {satir_no}: 'uzunluk(ifade)' 1 deger bekler.")
            return len(args[0])
        if ad == "hafizada_mi":
            if len(args) != 1:
                raise KaratHatasi(f"Satir {satir_no}: 'hafizada_mi(ad)' 1 isim bekler.")
            return str(args[0]) in self.bellek.degerler
        if ad == "ekle":
            if len(args) != 2 or not isinstance(args[0], list):
                raise KaratHatasi(f"Satir {satir_no}: 'ekle(dizi, deger)' ilk parametre olarak dizi bekler.")
            args[0].append(args[1])
            return args[0]
        if ad == "cikar":
            if len(args) != 1 or not isinstance(args[0], list) or not args[0]:
                raise KaratHatasi(f"Satir {satir_no}: 'cikar(dizi)' dolu bir dizi bekler.")
            return args[0].pop()
        raise KaratHatasi(f"Satir {satir_no}: Bilinmeyen yerlesik fonksiyon '{ad}'.")

    def cagrilari_coz(self, ifade, satir_no):
        ifade = ifade.strip()
        if not ifade:
            return None

        for fn_ad in self.yerlesik_adlar:
            pattern = rf"\b{re.escape(fn_ad)}\s*\("
            while True:
                m_fn = re.search(pattern, ifade)
                if not m_fn:
                    break
                bas_par = m_fn.end() - 1
                bit_par = self.kapanis_parantezi_bul(ifade, bas_par, satir_no, fn_ad)
                arg_metin = ifade[bas_par + 1 : bit_par].strip()
                arg_listesi = [
                    self.degerlendir(ham_arg, satir_no)
                    for ham_arg in (self.argumanlari_ayir(arg_metin) if arg_metin else [])
                ]
                donus = self.yerlesik_calistir(fn_ad, arg_listesi, satir_no)
                ifade = ifade[: m_fn.start()] + repr(donus) + ifade[bit_par + 1 :]

        for olay_ad in list(self.olaylar.keys()):
            pattern = rf"\b{re.escape(olay_ad)}\s*\("
            while True:
                m_fn = re.search(pattern, ifade)
                if not m_fn:
                    break
                bas_par = m_fn.end() - 1
                bit_par = self.kapanis_parantezi_bul(ifade, bas_par, satir_no, olay_ad)
                arg_metin = ifade[bas_par + 1 : bit_par].strip()
                arg_listesi = [
                    self.degerlendir(ham_arg, satir_no)
                    for ham_arg in (self.argumanlari_ayir(arg_metin) if arg_metin else [])
                ]
                donus = self.olay_calistir(olay_ad, arg_listesi, satir_no)
                ifade = ifade[: m_fn.start()] + repr(donus) + ifade[bit_par + 1 :]

        return ifade

    def degerlendir(self, ifade, satir_no=0):
        cozulmus = self.cagrilari_coz(ifade, satir_no)
        if cozulmus is None:
            return None

        ayrik_kelimeler = {
            "tut",
            "kalici",
            "birak",
            "olay",
            "dondur",
            "bak",
            "ise",
            "yoksa",
            "don",
            "kadar",
            "suresince",
            "yap",
            "sahne",
            "sayfa",
            "gec",
            "ver",
            "bitir",
            "ve",
            "veya",
            "degil",
            "dogru",
            "yanlis",
        }

        parcalar = re.split(r'("[^"]*"|\'[^\']*\')', cozulmus)
        for i, parca in enumerate(parcalar):
            if not (parca.startswith('"') or parca.startswith("'")):
                for ad, deger in list(self.bellek.degerler.items()):
                    if ad not in ayrik_kelimeler:
                        parca = re.sub(rf"\b{re.escape(ad)}\b", repr(deger), parca)
                parcalar[i] = parca

        ifade_py = "".join(parcalar)
        ifade_py = re.sub(r"\bve\b", "and", ifade_py)
        ifade_py = re.sub(r"\bveya\b", "or", ifade_py)
        ifade_py = re.sub(r"\bdegil\b", "not", ifade_py)
        ifade_py = re.sub(r"\bdogru\b", "True", ifade_py)
        ifade_py = re.sub(r"\byanlis\b", "False", ifade_py)

        try:
            return eval(ifade_py, {"__builtins__": {}}, {})
        except NameError as ne:
            raise KaratHatasi(f"Satir {satir_no}: Hafizada bulunmayan isim veya tanimsiz ifade ({ne}).")
        except ZeroDivisionError:
            raise KaratHatasi(f"Satir {satir_no}: Sifira bolme hatasi!")
        except Exception as e:
            raise KaratHatasi(f"Satir {satir_no}: Ifade cozumlenemedi ('{ifade.strip()}'). Detay: {e}")

    def olay_calistir(self, olay_ad, argumanlar, satir_no):
        olay = self.olaylar[olay_ad]
        parametreler = olay["parametreler"]
        govde = olay["govde"]

        if len(argumanlar) != len(parametreler):
            raise KaratHatasi(
                f"Satir {satir_no}: '{olay_ad}' olayi {len(parametreler)} parametre bekliyor, {len(argumanlar)} verildi."
            )

        eski_durum = self.bellek.anlik_kopya()
        for p_ad, deger in zip(parametreler, argumanlar):
            self.bellek.tut(p_ad, deger, satir_no)

        try:
            self.calistir(govde)
        except DonusDegeri as d:
            self.bellek.geri_yukle(eski_durum)
            return d.deger

        self.bellek.geri_yukle(eski_durum)
        return None

    def sahne_calistir(self, sahne_ad, satir_no):
        if sahne_ad not in self.sahneler:
            raise KaratHatasi(f"Satir {satir_no}: '{sahne_ad}' adinda bir sahne tanimlanmamis.")
        print(f"[Sahne: {sahne_ad}]")
        while True:
            try:
                self.calistir(self.sahneler[sahne_ad])
                break
            except SahneAtlama as hedef:
                sahne_ad = hedef.hedef_sahne
                if sahne_ad not in self.sahneler:
                    raise KaratHatasi(f"Satir {satir_no}: Gecis yapilan '{sahne_ad}' sahnesi bulunamadi.")
                print(f"[Sahne: {sahne_ad}]")

    def satirlari_temizle(self, ham_satirlar):
        temiz = []
        for no, satir in enumerate(ham_satirlar, start=1):
            once_tirnak = re.split(r'("[^"]*"|\'[^\']*\')', satir)
            for i, p in enumerate(once_tirnak):
                if not (p.startswith('"') or p.startswith("'")):
                    once_tirnak[i] = p.split("--", 1)[0]
            satir_temiz = "".join(once_tirnak).strip()
            if satir_temiz:
                temiz.append((no, satir_temiz))
        return temiz

    def blok_bul(self, satirlar, baslangic_idx):
        bas_no, _ = satirlar[baslangic_idx]
        derinlik = 0
        for idx in range(baslangic_idx, len(satirlar)):
            _, s = satirlar[idx]
            if re.match(r"^(bak\b.*\bise|don\b.*\byap|suresince\b.*\byap|olay\b.*|sahne\b.*|sayfa\b.*)\b", s):
                derinlik += 1
            elif s == "bitir":
                derinlik -= 1
                if derinlik == 0:
                    return idx
        raise KaratHatasi(f"Satir {bas_no}: Blok 'bitir' ile kapatilmamis.")

    def calistir(self, satirlar):
        idx = 0
        while idx < len(satirlar):
            satir_no, satir = satirlar[idx]

            m_kalici = re.match(r"^kalici\s+([a-zA-Z_]\w*)\s*=\s*(.+)$", satir)
            if m_kalici:
                ad, ifade = m_kalici.group(1), m_kalici.group(2)
                self.bellek.kalici_tut(ad, self.degerlendir(ifade, satir_no), satir_no)
                idx += 1
                continue

            m_tut = re.match(r"^tut\s+([a-zA-Z_]\w*)\s*=\s*(.+)$", satir)
            if m_tut:
                ad, ifade = m_tut.group(1), m_tut.group(2)
                self.bellek.tut(ad, self.degerlendir(ifade, satir_no), satir_no)
                idx += 1
                continue

            m_birak = re.match(r"^birak\s+([a-zA-Z_]\w*)$", satir)
            if m_birak:
                self.bellek.birak(m_birak.group(1), satir_no)
                idx += 1
                continue

            m_gec = re.match(r"^gec\s+([a-zA-Z_]\w*)$", satir)
            if m_gec:
                raise SahneAtlama(m_gec.group(1))

            m_olay = re.match(r"^olay\s+([a-zA-Z_]\w*)\s*\(([^)]*)\)\s*$", satir)
            if m_olay:
                olay_ad = m_olay.group(1)
                paramlar = [p.strip() for p in m_olay.group(2).split(",") if p.strip()]
                son_idx = self.blok_bul(satirlar, idx)
                self.olaylar[olay_ad] = {
                    "parametreler": paramlar,
                    "govde": satirlar[idx + 1 : son_idx],
                }
                idx = son_idx + 1
                continue

            m_sahne = re.match(r"^sahne\s+([a-zA-Z_]\w*)\s*$", satir)
            if m_sahne:
                sahne_ad = m_sahne.group(1)
                son_idx = self.blok_bul(satirlar, idx)
                self.sahneler[sahne_ad] = satirlar[idx + 1 : son_idx]
                self.sahne_calistir(sahne_ad, satir_no)
                idx = son_idx + 1
                continue

            m_sayfa = re.match(r"^sayfa\s+([a-zA-Z_]\w*)\s*$", satir)
            if m_sayfa:
                sayfa_ad = m_sayfa.group(1)
                son_idx = self.blok_bul(satirlar, idx)
                govde = satirlar[idx + 1 : son_idx]
                onceki_tampon = self.sayfa_tamponu
                self.sayfa_tamponu = []
                try:
                    self.calistir(govde)
                finally:
                    html_icerik = "\n".join(self.sayfa_tamponu)
                    self.sayfa_tamponu = onceki_tampon
                dosya_yolu = os.path.join(self.calisma_dizini, f"{sayfa_ad}.html")
                with open(dosya_yolu, "w", encoding="utf-8") as f:
                    f.write(html_icerik)
                print(f"[Sayfa olusturuldu: {sayfa_ad}.html]")
                idx = son_idx + 1
                continue

            m_dondur = re.match(r"^dondur\s+(.+)$", satir)
            if m_dondur:
                raise DonusDegeri(self.degerlendir(m_dondur.group(1), satir_no))

            m_ver = re.match(r"^ver\s+(.+)$", satir)
            if m_ver:
                sonuc = self.degerlendir(m_ver.group(1), satir_no)
                if self.sayfa_tamponu is not None:
                    self.sayfa_tamponu.append(str(sonuc))
                else:
                    print(sonuc)
                idx += 1
                continue

            m_bak = re.match(r"^bak\s+(.+?)\s+ise$", satir)
            if m_bak:
                kosul = m_bak.group(1)
                son_idx = self.blok_bul(satirlar, idx)
                ic_blok = satirlar[idx + 1 : son_idx]

                yoksa_idx = None
                ic_derinlik = 0
                for j, (_, s) in enumerate(ic_blok):
                    if re.match(r"^(bak\b.*\bise|don\b.*\byap|suresince\b.*\byap|olay\b.*|sahne\b.*|sayfa\b.*)\b", s):
                        ic_derinlik += 1
                    elif s == "bitir":
                        ic_derinlik -= 1
                    elif s == "yoksa" and ic_derinlik == 0:
                        yoksa_idx = j
                        break

                if yoksa_idx is not None:
                    dogru_blok = ic_blok[:yoksa_idx]
                    yanlis_blok = ic_blok[yoksa_idx + 1 :]
                else:
                    dogru_blok = ic_blok
                    yanlis_blok = []

                if self.degerlendir(kosul, satir_no):
                    self.calistir(dogru_blok)
                else:
                    self.calistir(yanlis_blok)

                idx = son_idx + 1
                continue

            m_don = re.match(r"^don\s+([a-zA-Z_]\w*)\s*=\s*(.+?)\s+kadar\s+(.+?)\s+yap$", satir)
            if m_don:
                sayac_adi = m_don.group(1)
                bas_deger = int(self.degerlendir(m_don.group(2), satir_no))
                bitis_deger = int(self.degerlendir(m_don.group(3), satir_no))
                son_idx = self.blok_bul(satirlar, idx)
                govde = satirlar[idx + 1 : son_idx]

                for sayac in range(bas_deger, bitis_deger + 1):
                    self.bellek.tut(sayac_adi, sayac, satir_no)
                    self.calistir(govde)

                idx = son_idx + 1
                continue

            m_suresince = re.match(r"^suresince\s+(.+?)\s+yap$", satir)
            if m_suresince:
                kosul = m_suresince.group(1)
                son_idx = self.blok_bul(satirlar, idx)
                govde = satirlar[idx + 1 : son_idx]

                while self.degerlendir(kosul, satir_no):
                    self.calistir(govde)

                idx = son_idx + 1
                continue

            m_guncelle = re.match(r"^([a-zA-Z_]\w*)\s*=\s*(.+)$", satir)
            if m_guncelle:
                ad, ifade = m_guncelle.group(1), m_guncelle.group(2)
                self.bellek.guncelle(ad, self.degerlendir(ifade, satir_no), satir_no)
                idx += 1
                continue

            m_tek = re.match(r"^([a-zA-Z_]\w*)\s*\((.*)\)$", satir)
            if m_tek:
                fn_ad = m_tek.group(1)
                if fn_ad in self.yerlesik_adlar or fn_ad in self.olaylar:
                    self.degerlendir(satir, satir_no)
                    idx += 1
                    continue

            raise KaratHatasi(f"Satir {satir_no}: Anlasilamayan komut veya soz dizimi -> '{satir}'")


def main():
    if len(sys.argv) < 2:
        print("Kullanim: python karat_v4.py <dosya.karat>")
        sys.exit(1)

    try:
        with open(sys.argv[1], "r", encoding="utf-8") as f:
            ham_satirlar = f.readlines()

        motor = KaratMotoru(calisma_dizini=os.path.dirname(os.path.abspath(sys.argv[1])))
        temiz_satirlar = motor.satirlari_temizle(ham_satirlar)
        motor.calistir(temiz_satirlar)
    except FileNotFoundError:
        print(f"Hata: '{sys.argv[1]}' dosyasi bulunamadi.")
        sys.exit(1)
    except KaratHatasi as h:
        print(f"Karat Hatasi -> {h}")
        sys.exit(1)


if __name__ == "__main__":
    main()
