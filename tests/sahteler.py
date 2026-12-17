from bot.models import Analiz


class SahteKaynak:
    def __init__(self, mailler=(), hata=None):
        self.mailler = list(mailler)
        self.hata = hata
        self.since_listesi = []

    def yeni_mailler(self, since):
        self.since_listesi.append(since)
        if self.hata:
            raise self.hata
        return [m for m in self.mailler if m.tarih > since]


class SahteBeyin:
    def __init__(self, hatalar=(), basarisiz_idler=()):
        self.hatalar = list(hatalar)
        self.basarisiz_idler = set(basarisiz_idler)
        self.cagrilar = []

    def analiz_et(self, mailler, ilgi):
        self.cagrilar.append((list(mailler), ilgi))
        if self.hatalar:
            h = self.hatalar.pop(0)
            if h:
                raise h
        ok = [m for m in mailler if m.id not in self.basarisiz_idler]
        return ([Analiz(m.id, "bilgi", False, None, None, None, "özet", None) for m in ok],
                [m for m in mailler if m.id in self.basarisiz_idler])


class SahteBildirici:
    def __init__(self, hata=None):
        self.mesajlar = []
        self.hata = hata

    def gonder(self, metin):
        if self.hata:
            raise self.hata
        self.mesajlar.append(metin)
