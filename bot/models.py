"""Botun veri yapıları."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

Seviye = Literal["acil", "cevap_bekliyor", "bilgi", "reklam"]
SEVIYELER: tuple[Seviye, ...] = ("acil", "cevap_bekliyor", "bilgi", "reklam")
SEVIYE_ADLARI: dict[str, str] = {
    "acil": "Acil",
    "cevap_bekliyor": "Cevap bekliyor",
    "bilgi": "Bilgi",
    "reklam": "Reklam / önemsiz",
}


@dataclass
class Mail:
    id: str
    uid: int
    gonderen: str
    konu: str
    tarih: datetime
    govde: str
    toplu: bool
    ekler: list[str] = field(default_factory=list)
    gmail_link: str = ""


@dataclass
class Analiz:
    mail_id: str
    seviye: Seviye
    kampanya_mi: bool
    karlilik_puani: int | None
    karlilik_nedeni: str | None
    son_tarih: str | None
    ozet: str
    yapilacak: str | None


@dataclass
class Rapor:
    id: int | None
    baslik: str
    baslangic: datetime
    bitis: datetime
    olusturma: datetime
    kalemler: list[tuple[Mail, Analiz]]
    basarisiz: list[Mail]
    hata: str | None = None

    def kampanyalar(self, min_puan: int = 0) -> list[tuple[Mail, Analiz]]:
        secilen = [(m, a) for m, a in self.kalemler
                   if a.kampanya_mi and (a.karlilik_puani or 0) >= min_puan]
        return sorted(secilen, key=lambda k: k[1].karlilik_puani or 0, reverse=True)

    def seviyede(self, seviye: Seviye) -> list[tuple[Mail, Analiz]]:
        return [(m, a) for m, a in self.kalemler if a.seviye == seviye]

    def sayilar(self) -> dict[str, int]:
        return {s: len(self.seviyede(s)) for s in SEVIYELER}
