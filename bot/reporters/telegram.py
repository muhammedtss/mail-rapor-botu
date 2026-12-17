"""Telegram'a kısa rapor özeti gönderir. Mail gövdeleri ASLA gönderilmez."""
from __future__ import annotations

import argparse
import sys
from datetime import date
from email.utils import parseaddr

import requests

from bot.models import Rapor
from bot.reporters import BildirimHatasi

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
         "Eylül", "Ekim", "Kasım", "Aralık"]
SINIR = 4096
_API = "https://api.telegram.org/bot{token}/{metot}"


def _gonderen_kisa(gonderen: str) -> str:
    ad, adres = parseaddr(gonderen)
    if ad:
        return ad
    return adres.split("@")[-1] if "@" in adres else (adres or "?")


def _tarih(iso: str | None) -> str | None:
    if not iso:
        return None
    try:
        g = date.fromisoformat(iso)
        return f"{g.day} {AYLAR[g.month - 1]}"
    except ValueError:
        return iso


def _kisalt(metin: str, n: int) -> str:
    metin = " ".join(metin.split())
    return metin if len(metin) <= n else metin[: n - 1] + "…"


def rapor_ozeti(rapor: Rapor, min_puan: int) -> str:
    b = rapor.bitis
    ust = [f"📬 {rapor.baslik} — {b.day} {AYLAR[b.month - 1]} {b:%H:%M}"]
    kampanyalar = rapor.kampanyalar(min_puan)
    satirlar = []
    for m, a in kampanyalar:
        son = _tarih(a.son_tarih)
        ek = f" (son gün {son})" if son else ""
        satirlar.append(f" • {_kisalt(_gonderen_kisa(m.gonderen), 40)}: {_kisalt(a.ozet, 140)}{ek} — {a.karlilik_puani}/10")
    s = rapor.sayilar()
    alt = [f"🔴 Acil: {s['acil']}   ✉️ Cevap bekliyor: {s['cevap_bekliyor']}   "
           f"ℹ️ Bilgi: {s['bilgi']}   🗑 Reklam: {s['reklam']}"]
    if rapor.basarisiz:
        alt.append(f"⚠️ {len(rapor.basarisiz)} mail analiz edilemedi")
    alt.append('Tam rapor: bilgisayardaki "Mail Raporu"')

    baslik = f"💰 {len(kampanyalar)} kârlı kampanya" if kampanyalar else "💰 Bugün kayda değer kampanya yok"

    def birlestir(secilen, kalan):
        orta = secilen + ([f" …ve {kalan} kampanya daha"] if kalan else [])
        return "\n".join(ust + [baslik] + orta + alt)

    n = len(satirlar)
    metin = birlestir(satirlar, 0)
    while len(metin) > SINIR and n > 0:
        n -= 1
        metin = birlestir(satirlar[:n], len(satirlar) - n)
    return metin


class TelegramBildirici:
    def __init__(self, token: str, chat_id: str, oturum: requests.Session | None = None):
        self.token = token
        self.chat_id = chat_id
        self.oturum = oturum or requests.Session()

    def _url(self, metot: str) -> str:
        return _API.format(token=self.token, metot=metot)

    def gonder(self, metin: str) -> None:
        try:
            y = self.oturum.post(self._url("sendMessage"), json={
                "chat_id": self.chat_id, "text": metin[:SINIR], "disable_web_page_preview": True}, timeout=30)
        except requests.RequestException as e:
            raise BildirimHatasi(f"Telegram'a ulaşılamadı: {type(e).__name__}") from e
        try:
            tamam = y.status_code == 200 and bool(y.json().get("ok"))
        except ValueError:
            tamam = False
        if not tamam:
            raise BildirimHatasi(f"Telegram mesajı reddetti (HTTP {y.status_code})")

    def baglanti_testi(self) -> None:
        try:
            y = self.oturum.get(self._url("getMe"), timeout=30)
        except requests.RequestException as e:
            raise BildirimHatasi(f"Telegram'a ulaşılamadı: {type(e).__name__}") from e
        if y.status_code != 200:
            raise BildirimHatasi("Telegram bot token'ı geçersiz")
        self.gonder("✅ Mail Rapor Botu bağlantı testi: bu mesajı görüyorsanız bildirimler çalışıyor.")


def chat_id_bul(token: str, oturum: requests.Session | None = None) -> str | None:
    oturum = oturum or requests.Session()
    y = oturum.get(_API.format(token=token, metot="getUpdates"), params={"timeout": 0}, timeout=30)
    if y.status_code != 200:
        return None
    for guncelleme in reversed(y.json().get("result", [])):
        mesaj = guncelleme.get("message") or {}
        if str(mesaj.get("text", "")).startswith("/start"):
            return str(mesaj["chat"]["id"])
    return None


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--chat-id", metavar="TOKEN", required=True)
    bulunan = chat_id_bul(p.parse_args().chat_id)
    if not bulunan:
        sys.exit(1)
    print(bulunan)
