"""Bildiriciler."""
from __future__ import annotations

from typing import Protocol


class BildirimHatasi(Exception):
    """Bildirim gönderilemedi."""


class Bildirici(Protocol):
    def gonder(self, metin: str) -> None: ...
