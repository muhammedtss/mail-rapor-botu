"""Günlük rapor saatleri, kaçırılan raporun telafisi, hata durumunda yeniden deneme."""
from __future__ import annotations

import logging
import threading
from datetime import datetime, time, timedelta
from typing import Callable

from bot.brain import Beyin, ClaudeHatasi, ClaudeLimitHatasi
from bot.config import Ayarlar
from bot.fetchers import MailAgHatasi, MailGirisHatasi, MailKaynagi
from bot.pipeline import rapor_uret
from bot.reporters import BildirimHatasi, Bildirici
from bot.reporters.telegram import rapor_ozeti
from bot.store import Depo

log = logging.getLogger(__name__)
GECIKME_TOLERANSI = timedelta(minutes=15)


def _saat(s: str) -> time:
    sa, dk = s.split(":")
    return time(int(sa), int(dk))


def _slotlar(gun, saatler: list[str], tz) -> list[datetime]:
    return [datetime.combine(gun, _saat(s), tzinfo=tz) for s in saatler]


def bekleyen_slot(simdi: datetime, saatler: list[str], son_tamamlanan: datetime | None,
                  ilk_calisma: bool) -> datetime | None:
    gunler = [simdi.date()] if ilk_calisma else [simdi.date() - timedelta(days=1), simdi.date()]
    gecmis = [s for g in gunler for s in _slotlar(g, saatler, simdi.tzinfo) if s <= simdi]
    if not gecmis:
        return None
    son = max(gecmis)
    if son_tamamlanan is not None and son_tamamlanan >= son:
        return None
    return son


def baslik_uret(slot: datetime, simdi: datetime) -> str:
    ad = "Sabah raporu" if slot.hour < 15 else "Akşam raporu"
    return ad + (" (gecikmeli)" if simdi - slot > GECIKME_TOLERANSI else "")


class Zamanlayici:
    def __init__(self, ayarlar: Ayarlar, depo: Depo, kaynak: MailKaynagi, beyin: Beyin,
                 bildirici: Bildirici, ilgi_okuyucu: Callable[[], str],
                 saat: Callable[[], datetime] = lambda: datetime.now().astimezone()):
        self.ayarlar = ayarlar
        self.depo = depo
        self.kaynak = kaynak
        self.beyin = beyin
        self.bildirici = bildirici
        self.ilgi_okuyucu = ilgi_okuyucu
        self.saat = saat
        self._kilit = threading.Lock()
        self._sonraki_deneme: datetime | None = None
        self._deneme_slotu: datetime | None = None
        self._uyarilanlar: set[tuple] = set()
        self._ag_hata_sayisi = 0

    def sonraki_slot(self) -> datetime:
        simdi = self.saat()
        adaylar = [s for g in (simdi.date(), simdi.date() + timedelta(days=1))
                   for s in _slotlar(g, self.ayarlar.rapor_saatleri, simdi.tzinfo) if s > simdi]
        return min(adaylar)

    def tik(self) -> None:
        simdi = self.saat()
        # Slottan sonra üretilmiş herhangi bir rapor (ör. "şimdi üret") o slotu kapsar.
        adaylar = [d for d in (self.depo.son_tamamlanan_slot(), self.depo.son_bitis()) if d]
        son = max(adaylar) if adaylar else None
        slot = bekleyen_slot(simdi, self.ayarlar.rapor_saatleri, son, ilk_calisma=self.depo.son_rapor() is None)
        if slot is None:
            return
        if self._deneme_slotu == slot and self._sonraki_deneme and simdi < self._sonraki_deneme:
            return
        self._calistir(slot, baslik_uret(slot, simdi))

    def simdi_calistir(self) -> None:
        self._calistir(None, "Anlık rapor")

    def calistir(self, durdur: threading.Event) -> None:
        while not durdur.is_set():
            try:
                self.tik()
            except Exception:
                log.exception("Zamanlayıcı turunda beklenmeyen hata")
            durdur.wait(60)

    def _bildir(self, metin: str) -> None:
        try:
            self.bildirici.gonder(metin)
        except BildirimHatasi as e:
            log.warning("Telegram bildirimi gönderilemedi: %s", e)
            self.depo.olay_kaydet("uyari", f"Telegram bildirimi gönderilemedi: {e}")

    def _bir_kez(self, slot, tur: str, metin: str) -> None:
        anahtar = (slot, tur)
        if anahtar not in self._uyarilanlar:
            self._uyarilanlar.add(anahtar)
            self._bildir(metin)

    def _ertele(self, slot, simdi: datetime, dakika: int) -> None:
        self._deneme_slotu = slot
        self._sonraki_deneme = simdi + timedelta(minutes=dakika)

    def _calistir(self, slot: datetime | None, baslik: str) -> None:
        with self._kilit:
            simdi = self.saat()
            try:
                rapor = rapor_uret(self.kaynak, self.beyin, self.depo, self.ilgi_okuyucu(), baslik,
                                   simdi, self.ayarlar.ilk_calisma_saat, slot)
            except ClaudeLimitHatasi:
                self.depo.olay_kaydet("uyari", "Claude kullanım limiti dolu; rapor erteleniyor")
                self._ertele(slot, simdi, self.ayarlar.limit_tekrar_dk)
                self._bir_kez(slot, "limit", "⏳ Rapor gecikiyor: Claude kullanım limiti dolu. "
                                             "Limit açılınca gönderilecek.")
                return
            except MailAgHatasi as e:
                self._ag_hata_sayisi += 1
                self.depo.olay_kaydet("uyari", str(e))
                self._ertele(slot, simdi, self.ayarlar.ag_tekrar_dk)
                if self._ag_hata_sayisi >= 3:
                    self._bir_kez(slot, "ag", "📡 Rapor gecikiyor: Gmail'e ulaşılamıyor (internet bağlantısını "
                                             "kontrol edin). Bağlantı gelince gönderilecek.")
                return
            except (MailGirisHatasi, ClaudeHatasi) as e:
                self.depo.olay_kaydet("hata", str(e))
                self._ertele(slot, simdi, self.ayarlar.limit_tekrar_dk)
                self._bir_kez(slot, "hata", f"❌ Rapor üretilemedi: {e}")
                return
            except Exception as e:
                log.exception("Rapor üretilirken beklenmeyen hata")
                self.depo.olay_kaydet("hata", f"Beklenmeyen hata: {type(e).__name__}: {e}")
                self._ertele(slot, simdi, self.ayarlar.ag_tekrar_dk)
                self._bir_kez(slot, "beklenmeyen", "❌ Rapor üretilemedi: beklenmeyen bir hata oluştu. "
                                                   "Ayrıntılar bilgisayardaki Durum sayfasında.")
                return
            self._ag_hata_sayisi = 0
            self._sonraki_deneme = None
            self._deneme_slotu = None
            self.depo.olay_kaydet("bilgi", f"{baslik} üretildi ({len(rapor.kalemler)} mail)")
            self._bildir(rapor_ozeti(rapor, self.ayarlar.telegram_min_puan))
