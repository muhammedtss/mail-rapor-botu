from datetime import datetime, timedelta
import pytest
from bot.brain import ClaudeLimitHatasi
from bot.pipeline import rapor_uret
from bot.store import Depo
from tests.sahteler import SahteKaynak, SahteBeyin
from tests.yardimci import mail, TZ

SIMDI = datetime(2026, 12, 17, 8, 0, tzinfo=TZ)


def uret(kaynak, beyin, depo, simdi=SIMDI, slot=None):
    return rapor_uret(kaynak, beyin, depo, "ilgi", "Sabah raporu", simdi, 24, slot)


def test_ilk_calisma_24_saat(tmp_path):
    k = SahteKaynak()
    r = uret(k, SahteBeyin(), Depo(tmp_path / "d.db"))
    assert k.since_listesi == [SIMDI - timedelta(hours=24)]
    assert r.baslangic == SIMDI - timedelta(hours=24) and r.bitis == SIMDI


def test_sonraki_calisma_son_bitisten(tmp_path):
    d = Depo(tmp_path / "d.db")
    uret(SahteKaynak(), SahteBeyin(), d)
    k = SahteKaynak()
    uret(k, SahteBeyin(), d, simdi=SIMDI + timedelta(hours=15))
    assert k.since_listesi == [SIMDI]


def test_gorulmus_atlanir(tmp_path):
    d = Depo(tmp_path / "d.db")
    m = mail(1, tarih=SIMDI - timedelta(hours=1))
    r1 = uret(SahteKaynak([m]), SahteBeyin(), d)
    b = SahteBeyin()
    # kaynak since'e rağmen aynı maili tekrar döndürse bile (sınır durumu) atlanmalı
    k = SahteKaynak([m]); k.yeni_mailler = lambda since: [m]
    r2 = uret(k, b, d, simdi=SIMDI + timedelta(hours=1))
    assert len(r1.kalemler) == 1 and r2.kalemler == [] and b.cagrilar == []


def test_ayni_mail_iki_kez_gelirse_tek(tmp_path):
    m = mail(1, tarih=SIMDI - timedelta(hours=1))
    r = uret(SahteKaynak([m, m]), SahteBeyin(), Depo(tmp_path / "d.db"))
    assert len(r.kalemler) == 1


def test_bos_rapor_kaydedilir(tmp_path):
    d = Depo(tmp_path / "d.db")
    r = uret(SahteKaynak(), SahteBeyin(), d, slot=SIMDI)
    assert r.id is not None and d.son_tamamlanan_slot() == SIMDI


def test_limit_hatasi_kaydetmez(tmp_path):
    d = Depo(tmp_path / "d.db")
    with pytest.raises(ClaudeLimitHatasi):
        uret(SahteKaynak([mail(1, tarih=SIMDI - timedelta(hours=1))]), SahteBeyin([ClaudeLimitHatasi()]), d)
    assert d.son_rapor() is None


def test_basarisizlar_rapora_girer(tmp_path):
    m1, m2 = mail(1, tarih=SIMDI - timedelta(hours=1)), mail(2, tarih=SIMDI - timedelta(hours=1))
    r = uret(SahteKaynak([m1, m2]), SahteBeyin(basarisiz_idler=[m2.id]), Depo(tmp_path / "d.db"))
    assert [m.id for m, _ in r.kalemler] == [m1.id] and r.basarisiz == [m2]
