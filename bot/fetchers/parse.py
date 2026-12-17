"""Ham RFC822 maili Mail nesnesine çevirir."""
from __future__ import annotations

import email
import email.policy
import re
from datetime import datetime
from email.message import EmailMessage
from urllib.parse import quote

from bs4 import BeautifulSoup

from bot.models import Mail


def _html_metne(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for etiket in soup(["script", "style", "head"]):
        etiket.decompose()
    return soup.get_text("\n")


def _sikistir(metin: str) -> str:
    metin = re.sub(r"[ \t\u00a0]+", " ", metin)
    metin = re.sub(r"\s*\n\s*", "\n", metin)
    return metin.strip()


def _icerik(parca) -> str:
    try:
        return parca.get_content()
    except (LookupError, UnicodeDecodeError):
        ham = parca.get_payload(decode=True) or b""
        return ham.decode("utf-8", errors="replace")


def _govde(msg: EmailMessage) -> str:
    duz, html = None, None
    for parca in msg.walk():
        if parca.is_multipart() or parca.get_content_disposition() == "attachment":
            continue
        tur = parca.get_content_type()
        if tur == "text/plain" and duz is None:
            duz = _icerik(parca)
        elif tur == "text/html" and html is None:
            html = _icerik(parca)
    if duz and duz.strip():
        return _sikistir(duz)
    if html:
        return _sikistir(_html_metne(html))
    return ""


def _ekler(msg: EmailMessage) -> list[str]:
    return [p.get_filename() or "adsız ek" for p in msg.walk()
            if p.get_content_disposition() == "attachment"]


def _toplu_mu(msg: EmailMessage) -> bool:
    if msg.get("List-Unsubscribe"):
        return True
    return str(msg.get("Precedence", "")).lower() in ("bulk", "list")


def ayristir(ham: bytes, uid: int, tarih: datetime, govde_limit: int, toplu_limit: int) -> Mail:
    msg = email.message_from_bytes(ham, policy=email.policy.default)
    mid = str(msg.get("Message-ID", "") or "").strip() or f"uid-{uid}"
    toplu = _toplu_mu(msg)
    govde = _govde(msg)[: toplu_limit if toplu else govde_limit]
    return Mail(
        id=mid,
        uid=uid,
        gonderen=str(msg.get("From", "") or ""),
        konu=str(msg.get("Subject", "") or "(konusuz)"),
        tarih=tarih,
        govde=govde,
        toplu=toplu,
        ekler=_ekler(msg),
        gmail_link="https://mail.google.com/mail/u/0/#search/rfc822msgid%3A" + quote(mid, safe=""),
    )
