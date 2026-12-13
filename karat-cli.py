import os
import sys
import json
import importlib.util

KARAT_DIZIN = os.path.expanduser("~/.local/share/karat")
ANA_DOSYA = os.path.join(KARAT_DIZIN, "karat.py")

def motor_yukle():
    if not os.path.exists(ANA_DOSYA):
        print(f"Hata: {ANA_DOSYA} bulunamadi.")
        sys.exit(1)
    spec = importlib.util.spec_from_file_location("karat_modulu", ANA_DOSYA)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def kontrol_et(dosya_yolu):
    if not os.path.exists(dosya_yolu):
        print(f"Hata: Dosya bulunamadi -> {dosya_yolu}")
        sys.exit(1)
    with open(dosya_yolu, "r", encoding="utf-8") as f:
        satirlar = f.readlines()
    uyari = 0
    for no, satir in enumerate(satirlar, 1):
        temiz = satir.strip()
        if not temiz or temiz.startswith("#"):
            continue
        if temiz.count('"') % 2 != 0 or temiz.count("'") % 2 != 0:
            print(f"[Satir {no}] Uyari: Kapatilmamis tirnak olabilir -> {temiz}")
            uyari += 1
        if temiz.count("(") != temiz.count(")"):
            print(f"[Satir {no}] Uyari: Parantez sayisi eslesmiyor -> {temiz}")
            uyari += 1
    print(f"Kontrol tamamlandi. Toplam satir: {len(satirlar)}, Uyari: {uyari}")

def calistir_dosya(dosya_yolu):
    if not os.path.exists(dosya_yolu):
        print(f"Hata: Dosya bulunamadi -> {dosya_yolu}")
        sys.exit(1)
    mod = motor_yukle()
    with open(dosya_yolu, "r", encoding="utf-8") as f:
        icerik = f.read()
    if hasattr(mod, "_v6_tokenlestir"):
        tokens = mod._v6_tokenlestir(icerik)
        print(f"Token sayisi: {len(tokens)}")
    if hasattr(mod, "KaratMotoru"):
        motor = mod.KaratMotoru()
        if hasattr(mod, "_v3_calistir_sarmal"):
            mod._v3_calistir_sarmal(motor, icerik)
        elif hasattr(motor, "calistir"):
            motor.calistir(motor.satirlari_temizle(icerik))
        else:
            print("Uyari: KaratMotoru icinde calistir metodu bulunamadi.")
    else:
        print("Uyari: karat.py icinde KaratMotoru sinifi bulunamadi.")

def butunluk_goster():
    mod = motor_yukle()
    bilgi = mod._v10_standart_bilgi() if hasattr(mod, "_v10_standart_bilgi") else {}
    rapor = mod._v10_butunluk_raporu(mod) if hasattr(mod, "_v10_butunluk_raporu") else {}
    print(json.dumps({"standart_bilgi": bilgi, "butunluk_raporu": rapor}, indent=2, ensure_ascii=False))

def main():
    if len(sys.argv) < 2:
        print("Kullanim:")
        print("  python3 karat-cli.py calistir <dosya.krt>")
        print("  python3 karat-cli.py kontrol <dosya.krt>")
        print("  python3 karat-cli.py butunluk")
        sys.exit(1)
    komut = sys.argv[1]
    if komut == "butunluk":
        butunluk_goster()
        return
    if len(sys.argv) < 3:
        print("Hata: Dosya yolu gerekli.")
        sys.exit(1)
    hedef = sys.argv[2]
    if komut == "calistir":
        calistir_dosya(hedef)
    elif komut == "kontrol":
        kontrol_et(hedef)
    else:
        print(f"Bilinmeyen komut: {komut}")
        sys.exit(1)

if __name__ == "__main__":
    main()
