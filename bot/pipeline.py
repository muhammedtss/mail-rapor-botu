"""Rapor hattı: çek → analiz et → kaydet. Bildirim zamanlayıcının işidir."""
from __future__ import annotations

import argparse
import logging
from datetime import datetime, timedelta

from bot.brain import Beyin, ClaudeLimitHatasi
from bot.fetchers import MailKaynagi
from bot.models import Rapor
from bot.store import Depo

log = logging.getLogger(__name__)
# Saat farkı ve Gmail'in arama gecikmesi yüzünden sınırdaki mailler kaybolmasın;
# örtüşen mailleri 'gorulen' tablosu eler.
ORTUSME = timedelta(minutes=15)


def rapor_uret(kaynak: MailKaynagi, beyin: Beyin, depo: Depo, ilgi: str, baslik: str,
               simdi: datetime, ilk_calisma_saat: int, slot: datetime | None) -> Rapor:
    son_bitis = depo.son_bitis()
    since = son_bitis or simdi - timedelta(hours=ilk_calisma_saat)
    gelenler = kaynak.yeni_mailler(since - ORTUSME if son_bitis else since)
    yeni, gorulen = [], set()
    for m in gelenler:
        if m.id in gorulen or depo.gorulmus_mu(m.id):
            continue
        gorulen.add(m.id)
        yeni.append(m)
    log.info("%d yeni mail (%d gelen)", len(yeni), len(gelenler))
    onceki = depo.onbellekten_al([m.id for m in yeni])
    kalan = [m for m in yeni if m.id not in onceki]
    try:
        analizler, basarisiz = beyin.analiz_et(kalan, ilgi) if kalan else ([], [])
    except ClaudeLimitHatasi as e:
        depo.onbellege_yaz(list(e.analizler))
        raise
    analiz_haritasi = {**onceki, **{a.mail_id: a for a in analizler}}
    kalemler = [(m, analiz_haritasi[m.id]) for m in yeni if m.id in analiz_haritasi]
    rapor = Rapor(None, baslik, since, simdi, datetime.now().astimezone(), kalemler, basarisiz, None)
    depo.rapor_kaydet(rapor, slot)
    return rapor


def _ornek_calistir(klasor: str, model: str) -> None:
    """Klasördeki .eml dosyalarıyla gerçek Claude'u deneyip özeti yazdırır."""
    import tempfile
    from pathlib import Path

    from bot.brain.claude_code import ClaudeCodeBeyin
    from bot.config import ilgi_oku
    from bot.fetchers.parse import ayristir
    from bot.reporters.telegram import rapor_ozeti

    simdi = datetime.now().astimezone()

    class Klasor:
        def yeni_mailler(self, since):
            return [ayristir(p.read_bytes(), i, simdi - timedelta(minutes=i), 4000, 500)
                    for i, p in enumerate(sorted(Path(klasor).glob("*.eml")), 1)]

    kok = Path(__file__).resolve().parent.parent
    with tempfile.TemporaryDirectory() as t:
        depo = Depo(Path(t) / "ornek.db")
        try:
            r = rapor_uret(Klasor(), ClaudeCodeBeyin(model, 15), depo, ilgi_oku(kok), "Örnek rapor",
                           simdi, 24, None)
        finally:
            depo.kapat()
        print(rapor_ozeti(r, 6))
        for m, a in r.kalemler:
            print(f"- [{a.seviye}] {m.konu} | kampanya={a.kampanya_mi} puan={a.karlilik_puani} | {a.ozet}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ornek", required=True, help=".eml dosyalarının olduğu klasör")
    p.add_argument("--model", default="haiku")
    a = p.parse_args()
    _ornek_calistir(a.ornek, a.model)
