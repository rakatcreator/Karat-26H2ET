import os
import importlib.util

KOK = os.path.dirname(os.path.abspath(__file__))
ANA_DOSYA = os.path.join(KOK, "karat.py")
KRT_DOSYA = os.path.join(KOK, "tests", "v10_uc_tan_uca.krt")

spec = importlib.util.spec_from_file_location("karat_v10_test", ANA_DOSYA)
karat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(karat)

with open(KRT_DOSYA, "r", encoding="utf-8") as f:
    kaynak = f.read()

print("1) v6 Token sayisi:", len(karat._v6_tokenlestir(kaynak)))
print("2) v5 Paketler:", karat._v5_paket_listele())

motor = karat.KaratMotoru()
karat._v3_calistir_sarmal(motor, kaynak)
print("3) v3 Fonksiyon sonucu:", motor.bellek.al("sonuc"))
print("4) v4 Nesne durumu:", motor.bellek.al("m").__alanlar__)

v8_rapor = karat._v8_gorevleri_calistir([lambda: 6 * 7, lambda: "v8-tamam"])
print("5) v8 Gorev raporu:", v8_rapor)

v9_ist = karat._v9_istatistik([12, 18, 24, 30])
v9_noron = karat._v9_yapay_noron([0.7, -0.3], [0.9, 0.5], 0.05)
print("6) v9 Istatistik:", v9_ist)
print("7) v9 Yapay noron:", v9_noron)

v10_rapor = karat._v10_butunluk_raporu(karat)
print("8) v10 Butunluk:", v10_rapor)
