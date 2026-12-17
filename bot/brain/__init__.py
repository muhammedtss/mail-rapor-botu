"""Analiz beyni."""
from __future__ import annotations

from typing import Protocol

from bot.models import Analiz, Mail


class ClaudeLimitHatasi(Exception):
    """Claude kullanım limiti dolu; daha sonra yeniden denenmeli."""


class ClaudeHatasi(Exception):
    """Claude çalıştırılamadı (kurulu değil, giriş yok...)."""


class Beyin(Protocol):
    def analiz_et(self, mailler: list[Mail], ilgi: str) -> tuple[list[Analiz], list[Mail]]: ...
