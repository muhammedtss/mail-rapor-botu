"""Gmail'i IMAP ile SALT OKUNUR okur (okundu işaretlemez, hiçbir şeyi değiştirmez)."""
from __future__ import annotations

import imaplib
import re
import socket
from datetime import datetime, timedelta, timezone
from typing import Callable

from bot.fetchers import MailAgHatasi, MailGirisHatasi
from bot.fetchers.parse import ayristir
from bot.models import Mail

_UID = re.compile(rb"UID (\d+)")
_ARALIK = 50


def _varsayilan_imap() -> imaplib.IMAP4_SSL:
    return imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=60)


class GmailImap:
    def __init__(self, adres: str, sifre: str, govde_limit: int, toplu_limit: int,
                 imap_fabrika: Callable[[], imaplib.IMAP4_SSL] = _varsayilan_imap):
        self.adres = adres
        self.sifre = sifre.replace(" ", "")
        self.govde_limit = govde_limit
        self.toplu_limit = toplu_limit
        self.imap_fabrika = imap_fabrika

    def _baglan(self):
        try:
            imap = self.imap_fabrika()
        except (OSError, socket.timeout) as e:
            raise MailAgHatasi(f"Gmail'e bağlanılamadı: {e}") from e
        try:
            imap.login(self.adres, self.sifre)
        except imaplib.IMAP4.error as e:
            raise MailGirisHatasi(
                "Gmail girişi reddedildi. Uygulama şifresini ve IMAP'ın açık olduğunu kontrol edin."
            ) from e
        except OSError as e:
            raise MailAgHatasi(f"Gmail bağlantısı koptu: {e}") from e
        return imap

    def baglanti_testi(self) -> None:
        imap = self._baglan()
        try:
            imap.select("INBOX", readonly=True)
        finally:
            _kapat(imap)

    def yeni_mailler(self, since: datetime) -> list[Mail]:
        imap = self._baglan()
        try:
            durum, _ = imap.select("INBOX", readonly=True)
            if durum != "OK":
                raise MailGirisHatasi("Gelen kutusu açılamadı")
            gun = (since - timedelta(days=1)).strftime("%d-%b-%Y")
            _, veri = imap.uid("SEARCH", None, f"SINCE {gun}")
            uidler = (veri[0] or b"").split() if veri else []
            mailler: list[Mail] = []
            for i in range(0, len(uidler), _ARALIK):
                grup = b",".join(uidler[i:i + _ARALIK])
                _, yanit = imap.uid("FETCH", grup, "(UID INTERNALDATE BODY.PEEK[])")
                mailler.extend(self._coz(yanit, since))
            return mailler
        except (OSError, socket.timeout, imaplib.IMAP4.abort) as e:
            raise MailAgHatasi(f"Gmail okunurken bağlantı koptu: {e}") from e
        finally:
            _kapat(imap)

    def _coz(self, yanit, since: datetime) -> list[Mail]:
        sonuc = []
        for parca in yanit or []:
            if not isinstance(parca, tuple):
                continue
            baslik, ham = parca
            uid_m = _UID.search(baslik)
            zaman = imaplib.Internaldate2tuple(baslik)
            if not uid_m or zaman is None:
                continue
            tarih = datetime.fromtimestamp(_epoch(zaman), tz=timezone.utc).astimezone()
            if tarih <= since:
                continue
            sonuc.append(ayristir(ham, int(uid_m.group(1)), tarih, self.govde_limit, self.toplu_limit))
        return sonuc


def _epoch(zaman) -> float:
    import time
    return time.mktime(zaman)


def _kapat(imap) -> None:
    try:
        imap.logout()
    except Exception:
        pass
