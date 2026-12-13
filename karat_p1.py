import ast, os, random, re, sys, time

class KaratHatasi(Exception): pass
class DonusDegeri(Exception):
    def __init__(self, deger): self.deger = deger
class SahneAtlama(Exception):
    def __init__(self, hedef): self.hedef = hedef

class Bellek:
    def __init__(self):
        self.degerler, self.kalicilar = {}, set()
    def tut(self, ad, deger, no):
        if ad in self.kalicilar: raise KaratHatasi(f"Satir {no}: '{ad}' kalici, degistirilemez.")
        self.degerler[ad] = deger
    def kalici_tut(self, ad, deger, no):
        if ad in self.degerler and ad not in self.kalicilar:
            raise KaratHatasi(f"Satir {no}: '{ad}' zaten degisken, kalici yapilamaz.")
        self.degerler[ad] = deger; self.kalicilar.add(ad)
    def guncelle(self, ad, deger, no):
        if ad in self.kalicilar: raise KaratHatasi(f"Satir {no}: '{ad}' kalici, uzerine yazilamaz.")
        if ad not in self.degerler: raise KaratHatasi(f"Satir {no}: '{ad}' hafizada yok.")
        self.degerler[ad] = deger
    def birak(self, ad, no):
        if ad in self.kalicilar: raise KaratHatasi(f"Satir {no}: '{ad}' kalici, silinemez.")
        if ad not in self.degerler: raise KaratHatasi(f"Satir {no}: '{ad}' zaten hafizada degil.")
        del self.degerler[ad]
    def kopyala(self): return self.degerler.copy(), self.kalicilar.copy()
    def yukle(self, d): self.degerler, self.kalicilar = d
