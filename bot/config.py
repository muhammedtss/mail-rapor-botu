"""config.yaml, veri/.env ve ilgi listesini yükler."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import re

import yaml
from dotenv import dotenv_values


class EksikAyar(Exception):
    """Gerekli bir ayar ya da sır eksik."""


@dataclass
class Ayarlar:
    rapor_saatleri: list[str] = field(default_factory=lambda: ["08:00", "23:00"])
    model: str = "sonnet"
    grup_boyutu: int = 15
    govde_limit: int = 4000
    toplu_limit: int = 500
    telegram_min_puan: int = 6
    port: int = 8790
    limit_tekrar_dk: int = 30
    ag_tekrar_dk: int = 5
    ilk_calisma_saat: int = 24
    log_gun: int = 7


@dataclass
class Sirlar:
    gmail_adres: str
    gmail_sifre: str
    telegram_token: str
    telegram_chat_id: str

    def degerler(self) -> list[str]:
        return [v for v in (self.gmail_sifre, self.telegram_token) if v]


_SIR_ALANLARI = {
    "GMAIL_ADRES": "gmail_adres",
    "GMAIL_UYGULAMA_SIFRESI": "gmail_sifre",
    "TELEGRAM_TOKEN": "telegram_token",
    "TELEGRAM_CHAT_ID": "telegram_chat_id",
}


def ilgi_oku(kok: Path) -> str:
    ozel = kok / "veri" / "ilgi_alanlari.md"
    dosya = ozel if ozel.exists() else kok / "ilgi_alanlari.ornek.md"
    return dosya.read_text(encoding="utf-8")


def yukle(kok: Path) -> tuple[Ayarlar, Sirlar, str]:
    ham = yaml.safe_load((kok / "config.yaml").read_text(encoding="utf-8")) or {}
    ozel = kok / "veri" / "config.yaml"  # arkadaşın kendi ayarları; güncellemede ezilmez
    if ozel.exists():
        ham.update(yaml.safe_load(ozel.read_text(encoding="utf-8")) or {})
    bilinen = Ayarlar.__dataclass_fields__.keys()
    ayarlar = Ayarlar(**{k: v for k, v in ham.items() if k in bilinen})
    for saat in ayarlar.rapor_saatleri:
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(saat))
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            raise EksikAyar(f"config.yaml içinde geçersiz rapor saati: {saat!r} (örnek: \"08:00\")")

    env = dotenv_values(kok / "veri" / ".env")
    degerler = {}
    for anahtar, alan in _SIR_ALANLARI.items():
        deger = (env.get(anahtar) or "").strip()
        if not deger:
            raise EksikAyar(f"veri/.env içinde {anahtar} eksik")
        degerler[alan] = deger
    return ayarlar, Sirlar(**degerler), ilgi_oku(kok)
