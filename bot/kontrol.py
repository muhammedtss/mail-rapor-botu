"""Gmail / Claude / Telegram bağlantı testleri. Kurulum betiği ve Durum sayfası kullanır.

Kullanım: python -m bot.kontrol [gmail|claude|telegram|hepsi]
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

from bot.config import Ayarlar, Sirlar

Testci = Callable[[], None]
SIRA = ("gmail", "claude", "telegram")


def maskele(metin: str, sirlar: Sirlar) -> str:
    for deger in sirlar.degerler():
        for bicim in {deger, deger.replace(" ", "")}:
            if bicim:
                metin = metin.replace(bicim, "***")
    return metin


def testciler_olustur(ayarlar: Ayarlar, sirlar: Sirlar) -> dict[str, Testci]:
    from bot.brain.claude_code import ClaudeCodeBeyin
    from bot.fetchers.gmail_imap import GmailImap
    from bot.reporters.telegram import TelegramBildirici

    return {
        "gmail": GmailImap(sirlar.gmail_adres, sirlar.gmail_sifre, 1, 1).baglanti_testi,
        "claude": ClaudeCodeBeyin(ayarlar.model, 1).baglanti_testi,
        "telegram": TelegramBildirici(sirlar.telegram_token, sirlar.telegram_chat_id).baglanti_testi,
    }


def hepsini_test_et(testciler: dict[str, Testci]) -> dict[str, tuple[bool, str]]:
    sonuc = {}
    for ad, testci in testciler.items():
        try:
            testci()
            sonuc[ad] = (True, "Çalışıyor")
        except Exception as e:  # her hatayı kullanıcıya göster
            sonuc[ad] = (False, str(e) or type(e).__name__)
    return sonuc


def main(argv: list[str] | None = None, kok: Path | None = None,
         testciler: dict[str, Testci] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    secim = argv[0] if argv else "hepsi"
    if testciler is None:
        from bot.config import yukle
        ayarlar, sirlar, _ = yukle(kok or Path(__file__).resolve().parent.parent)
        testciler = testciler_olustur(ayarlar, sirlar)
    if secim != "hepsi":
        testciler = {secim: testciler[secim]}
    sonuc = hepsini_test_et(testciler)
    for ad, (tamam, mesaj) in sonuc.items():
        print(f"✔ {ad}" if tamam else f"✘ {ad}: {mesaj}")
    return 0 if all(t for t, _ in sonuc.values()) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
