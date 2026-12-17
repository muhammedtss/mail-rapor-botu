import logging
import shutil
from pathlib import Path
import pytest
import main as giris
from bot.config import Sirlar

KOK = Path(__file__).resolve().parent.parent
ENV = "GMAIL_ADRES=a@gmail.com\nGMAIL_UYGULAMA_SIFRESI=gizli sifre\nTELEGRAM_TOKEN=123:TOK\nTELEGRAM_CHAT_ID=1\n"


@pytest.fixture
def kok(tmp_path):
    shutil.copy(KOK / "config.yaml", tmp_path)
    shutil.copy(KOK / "ilgi_alanlari.ornek.md", tmp_path)
    (tmp_path / "veri").mkdir()
    (tmp_path / "veri" / ".env").write_text(ENV, encoding="utf-8")
    yield tmp_path
    giris.loglari_kapat()


class Sunucu:
    def __init__(self):
        self.cagrilar = []

    def __call__(self, app, host, port):
        self.cagrilar.append((host, port))


class SahteZ:
    def __init__(self, *a, **k):
        self.calisti = False

    def calistir(self, durdur):
        self.calisti = True
        durdur.wait(5)

    def simdi_calistir(self):
        pass

    def sonraki_slot(self):
        return None


def test_normal_baslangic(kok):
    s = Sunucu()
    assert giris.main(kok, sunucu=s, zamanlayici_sinifi=SahteZ) == 0
    assert s.cagrilar == [("127.0.0.1", 8790)]
    assert (kok / "veri" / "bot.db").exists()


def test_ikinci_ornek_cikar(kok):
    tutulan = giris.kilit_al(kok / "veri" / "bot.lock")
    assert tutulan is not None
    s = Sunucu()
    try:
        assert giris.main(kok, sunucu=s, zamanlayici_sinifi=SahteZ) == 0
        assert s.cagrilar == []
    finally:
        giris.kilit_birak(tutulan)


def test_eksik_ayar_kod_2(kok):
    (kok / "veri" / ".env").write_text("GMAIL_ADRES=a\n", encoding="utf-8")
    s = Sunucu()
    assert giris.main(kok, sunucu=s, zamanlayici_sinifi=SahteZ) == 2
    assert s.cagrilar == []
    assert "eksik" in (kok / "veri" / "logs" / "bot.log").read_text(encoding="utf-8")


def test_log_maskeli(kok):
    giris.log_kur(kok / "veri" / "logs", 7, Sirlar("a", "gizli sifre", "123:TOK", "1"))
    logging.getLogger("x").warning("şifre %s token %s", "gizlisifre", "123:TOK")
    giris.loglari_kapat()
    icerik = (kok / "veri" / "logs" / "bot.log").read_text(encoding="utf-8")
    assert "gizli" not in icerik and "123:TOK" not in icerik and "***" in icerik


class KayitZ(SahteZ):
    calisanlar = []

    def calistir(self, durdur):
        KayitZ.calisanlar.append(self)


def test_port_doluysa_zamanlayici_calismaya_devam(kok):  # inceleme #15
    def dolu(app, host, port):
        raise OSError("port kullanımda")
    KayitZ.calisanlar.clear()
    assert giris.main(kok, sunucu=dolu, zamanlayici_sinifi=KayitZ) == 1
    assert len(KayitZ.calisanlar) == 1
    from bot.store import Depo
    d = Depo(kok / "veri" / "bot.db")
    assert any("8790" in m for _, _, m in d.son_olaylar())
    d.kapat()
