from datetime import datetime, timedelta
from bot.brain import ClaudeLimitHatasi, ClaudeHatasi
from bot.config import Ayarlar
from bot.fetchers import MailAgHatasi
from bot.reporters import BildirimHatasi
from bot.scheduler import bekleyen_slot, baslik_uret, Zamanlayici
from bot.store import Depo
from tests.sahteler import SahteKaynak, SahteBeyin, SahteBildirici
from tests.yardimci import mail, TZ

S = ["08:00", "23:00"]


def t(gun, saat, dk=0):
    return datetime(2026, 12, gun, saat, dk, tzinfo=TZ)


def test_slot_08_09_15te():
    assert bekleyen_slot(t(17, 9, 15), S, t(16, 23), False) == t(17, 8)


def test_birden_fazla_kacirilan_tek_slot():
    assert bekleyen_slot(t(17, 10), S, t(15, 8), False) == t(17, 8)


def test_gece_yarisi_sonrasi():
    assert bekleyen_slot(t(18, 0, 30), S, t(17, 8), False) == t(17, 23)


def test_tamamlanmissa_none():
    assert bekleyen_slot(t(17, 9), S, t(17, 8), False) is None


def test_ilk_calisma_dunu_telafi_etmez():
    assert bekleyen_slot(t(17, 7), S, None, True) is None
    assert bekleyen_slot(t(17, 9), S, None, True) == t(17, 8)


def test_baslik_gecikmeli():
    assert baslik_uret(t(17, 8), t(17, 8, 1)) == "Sabah raporu"
    assert baslik_uret(t(17, 23), t(17, 23, 5)) == "Akşam raporu"
    assert baslik_uret(t(17, 8), t(17, 9, 15)) == "Sabah raporu (gecikmeli)"


class Saat:
    def __init__(self, simdi):
        self.simdi = simdi

    def __call__(self):
        return self.simdi


def kur(tmp_path, beyin, kaynak=None, saat=None, bildirici=None):
    depo = Depo(tmp_path / "d.db")
    saat = saat or Saat(t(17, 8, 1))
    bildirici = bildirici or SahteBildirici()
    kaynak = kaynak or SahteKaynak([mail(1, tarih=t(17, 7))])
    z = Zamanlayici(Ayarlar(), depo, kaynak, beyin, bildirici, lambda: "ilgi", saat)
    return z, depo, bildirici, saat


def test_basarili_tik_rapor_ve_bildirim(tmp_path):
    z, depo, b, _ = kur(tmp_path, SahteBeyin())
    z.tik()
    assert depo.son_tamamlanan_slot() == t(17, 8)
    assert len(b.mesajlar) == 1 and b.mesajlar[0].startswith("📬 Sabah raporu")
    z.tik()
    assert len(b.mesajlar) == 1  # aynı slot tekrar üretilmez


def test_limit_sonrasi_bekler_ve_tek_bildirim(tmp_path):
    beyin = SahteBeyin([ClaudeLimitHatasi(), None])
    z, depo, b, saat = kur(tmp_path, beyin)
    z.tik(); z.tik()
    assert len(beyin.cagrilar) == 1
    assert len(b.mesajlar) == 1 and "limit" in b.mesajlar[0]
    saat.simdi += timedelta(minutes=30)
    z.tik()
    assert depo.son_rapor() is not None and depo.son_rapor().baslik == "Sabah raporu (gecikmeli)"
    assert len(b.mesajlar) == 2 and b.mesajlar[1].startswith("📬")


def test_ag_hatasi_ucuncude_uyari(tmp_path):
    k = SahteKaynak(hata=MailAgHatasi("yok"))
    z, depo, b, saat = kur(tmp_path, SahteBeyin(), kaynak=k)
    for _ in range(3):
        z.tik()
        saat.simdi += timedelta(minutes=5)
    assert len(k.since_listesi) == 3
    assert len(b.mesajlar) == 1 and "internet" in b.mesajlar[0].lower()
    z.tik()
    assert len(b.mesajlar) == 1


def test_kalici_hata_bir_kez_bildirilir(tmp_path):
    z, depo, b, saat = kur(tmp_path, SahteBeyin([ClaudeHatasi("Claude Code'a giriş yapılmamış"),
                                                  ClaudeHatasi("Claude Code'a giriş yapılmamış")]))
    z.tik()
    saat.simdi += timedelta(minutes=30)
    z.tik()
    assert len(b.mesajlar) == 1 and b.mesajlar[0].startswith("❌ Rapor üretilemedi")
    assert any("giriş" in m for _, _, m in depo.son_olaylar())


def test_telegram_hatasi_raporu_bozmaz(tmp_path):
    z, depo, b, _ = kur(tmp_path, SahteBeyin(), bildirici=SahteBildirici(hata=BildirimHatasi("x")))
    z.tik()
    assert depo.son_tamamlanan_slot() == t(17, 8)


def test_simdi_calistir_slotsuz(tmp_path):
    z, depo, b, _ = kur(tmp_path, SahteBeyin(), saat=Saat(t(17, 7)))
    z.simdi_calistir()
    assert depo.son_rapor().baslik == "Anlık rapor" and depo.son_tamamlanan_slot() is None


def test_sonraki_slot(tmp_path):
    z, *_ = kur(tmp_path, SahteBeyin(), saat=Saat(t(17, 23, 30)))
    assert z.sonraki_slot() == t(18, 8)


def test_anlik_rapor_gecmis_slotu_kapsar(tmp_path):
    z, depo, b, saat = kur(tmp_path, SahteBeyin(), saat=Saat(t(17, 15)))
    z.simdi_calistir()
    saat.simdi += timedelta(minutes=1)
    z.tik()
    assert len(b.mesajlar) == 1 and len(depo.rapor_listesi()) == 1
