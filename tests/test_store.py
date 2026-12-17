from datetime import datetime, timedelta
from bot.models import Rapor
from bot.store import Depo
from tests.yardimci import mail, analiz, TZ

T = datetime(2026, 12, 17, 8, 0, tzinfo=TZ)


def rapor(kalemler=(), basarisiz=(), bitis=T):
    return Rapor(None, "Sabah raporu", bitis - timedelta(hours=9), bitis, bitis, list(kalemler), list(basarisiz), None)


def test_rapor_gidis_donus(tmp_path):
    d = Depo(tmp_path / "bot.db")
    m = mail(1, ekler=["a.pdf"])
    a = analiz(m, "reklam", True, 8, son_tarih="2026-12-19")
    rid = d.rapor_kaydet(rapor([(m, a)]), slot=T)
    r = d.rapor_getir(rid)
    assert r.id == rid and r.baslik == "Sabah raporu"
    assert r.kalemler == [(m, a)]
    assert r.bitis == T and r.bitis.utcoffset() == timedelta(hours=3)


def test_gorulmus_mu(tmp_path):
    d = Depo(tmp_path / "bot.db")
    m1, m2 = mail(1), mail(2)
    d.rapor_kaydet(rapor([(m1, analiz(m1))], [m2]), slot=None)
    assert d.gorulmus_mu(m1.id) is True
    assert d.gorulmus_mu(m2.id) is False


def test_son_tamamlanan_slot(tmp_path):
    d = Depo(tmp_path / "bot.db")
    d.rapor_kaydet(rapor(), slot=T)
    d.rapor_kaydet(rapor(bitis=T + timedelta(hours=1)), slot=None)
    assert d.son_tamamlanan_slot() == T
    assert d.son_bitis() == T + timedelta(hours=1)
    assert d.son_rapor().bitis == T + timedelta(hours=1)
    assert [x[0] for x in d.rapor_listesi()] == [2, 1]


def test_bos_depo(tmp_path):
    d = Depo(tmp_path / "bot.db")
    assert d.son_rapor() is None and d.son_bitis() is None and d.son_tamamlanan_slot() is None
    assert d.rapor_getir(99) is None


def test_olaylar(tmp_path):
    d = Depo(tmp_path / "bot.db")
    d.olay_kaydet("hata", "Gmail girişi reddedildi")
    (zaman, tur, mesaj), = d.son_olaylar()
    assert tur == "hata" and "Gmail" in mesaj


def test_kapat_dosyayi_birakir(tmp_path):
    yol = tmp_path / "bot.db"
    d = Depo(yol)
    d.olay_kaydet("bilgi", "x")
    d.kapat()
    yol.unlink()
    assert not yol.exists()
