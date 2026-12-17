"""Mail kaynakları."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol

from bot.models import Mail


class MailGirisHatasi(Exception):
    """Mail hesabına giriş yapılamadı (yanlış şifre, IMAP kapalı...)."""


class MailAgHatasi(Exception):
    """Mail sunucusuna ulaşılamadı."""


class MailKaynagi(Protocol):
    def yeni_mailler(self, since: datetime) -> list[Mail]: ...
