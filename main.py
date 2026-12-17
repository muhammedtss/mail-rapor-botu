"""Mail Rapor Botu servisi: zamanlayıcı + yerel arayüz, tek süreç.

Görev Zamanlayıcı oturum açılışında `pythonw main.py` ile başlatır.
"""
from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Callable

from bot.config import EksikAyar, Sirlar, ilgi_oku, yukle
from bot.kontrol import maskele

log = logging.getLogger("mailbot")
_KOK = Path(__file__).resolve().parent


# --- tek örnek kilidi -------------------------------------------------------
def kilit_al(yol: Path):
    yol.parent.mkdir(parents=True, exist_ok=True)
    dosya = open(yol, "a+")
    try:
        if sys.platform == "win32":
            import msvcrt
            dosya.seek(0)
            msvcrt.locking(dosya.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(dosya, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        dosya.close()
        return None
    return dosya


def kilit_birak(dosya) -> None:
    try:
        if sys.platform == "win32":
            import msvcrt
            dosya.seek(0)
            msvcrt.locking(dosya.fileno(), msvcrt.LK_UNLCK, 1)
    except OSError:
        pass
    dosya.close()


# --- log ---------------------------------------------------------------------
class _Maske(logging.Filter):
    def __init__(self, sirlar: Sirlar | None):
        super().__init__()
        self.sirlar = sirlar

    def filter(self, kayit: logging.LogRecord) -> bool:
        if self.sirlar:
            kayit.msg = maskele(kayit.getMessage(), self.sirlar)
            kayit.args = None
            if kayit.exc_info:
                kayit.exc_text = maskele(logging.Formatter().formatException(kayit.exc_info), self.sirlar)
                kayit.exc_info = None
        return True


def log_kur(klasor: Path, gun: int, sirlar: Sirlar | None) -> None:
    loglari_kapat()
    klasor.mkdir(parents=True, exist_ok=True)
    h = TimedRotatingFileHandler(klasor / "bot.log", when="midnight", backupCount=gun, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    h.addFilter(_Maske(sirlar))
    kok = logging.getLogger()
    kok.addHandler(h)
    kok.setLevel(logging.INFO)


def loglari_kapat() -> None:
    kok = logging.getLogger()
    for h in list(kok.handlers):
        if isinstance(h, TimedRotatingFileHandler):
            kok.removeHandler(h)
            h.close()


# --- giriş -------------------------------------------------------------------
def _waitress(app, host: str, port: int) -> None:
    from waitress import serve
    serve(app, host=host, port=port, threads=4)


def main(kok: Path = _KOK, sunucu: Callable = _waitress, zamanlayici_sinifi=None) -> int:
    veri = kok / "veri"
    try:
        ayarlar, sirlar, _ = yukle(kok)
    except EksikAyar as e:
        log_kur(veri / "logs", 7, None)
        log.error("Ayar eksik, bot başlatılamadı: %s. Kurulumu yeniden çalıştırın.", e)
        return 2
    log_kur(veri / "logs", ayarlar.log_gun, sirlar)

    kilit = kilit_al(veri / "bot.lock")
    if kilit is None:
        log.info("Bot zaten çalışıyor; bu kopya kapanıyor.")
        return 0

    from bot.brain.claude_code import ClaudeCodeBeyin
    from bot.fetchers.gmail_imap import GmailImap
    from bot.kontrol import hepsini_test_et, testciler_olustur
    from bot.reporters.telegram import TelegramBildirici
    from bot.scheduler import Zamanlayici
    from bot.store import Depo
    from bot.web.app import uygulama_olustur

    depo = Depo(veri / "bot.db")
    zamanlayici = (zamanlayici_sinifi or Zamanlayici)(
        ayarlar, depo,
        GmailImap(sirlar.gmail_adres, sirlar.gmail_sifre, ayarlar.govde_limit, ayarlar.toplu_limit),
        ClaudeCodeBeyin(ayarlar.model, ayarlar.grup_boyutu),
        TelegramBildirici(sirlar.telegram_token, sirlar.telegram_chat_id),
        lambda: ilgi_oku(kok))
    durdur = threading.Event()
    is_parcacigi = threading.Thread(target=zamanlayici.calistir, args=(durdur,), daemon=True, name="zamanlayici")
    is_parcacigi.start()

    app = uygulama_olustur(depo, zamanlayici, ayarlar, sirlar, veri / "logs",
                           kontrol_fn=lambda: hepsini_test_et(testciler_olustur(ayarlar, sirlar)))
    log.info("Bot başladı: http://127.0.0.1:%d", ayarlar.port)
    try:
        sunucu(app, host="127.0.0.1", port=ayarlar.port)
    except Exception as e:
        # Arayüz açılamasa da raporlar Telegram'a gitmeye devam etsin.
        log.exception("Arayüz açılamadı")
        depo.olay_kaydet("hata", f"Arayüz açılamadı (port {ayarlar.port}): {e}. Raporlar Telegram'a gitmeye "
                                 f"devam ediyor; config.yaml'da port'u değiştirin.")
        is_parcacigi.join()
        kilit_birak(kilit)
        return 1
    durdur.set()
    kilit_birak(kilit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
