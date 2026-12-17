from datetime import datetime
import shutil
from pathlib import Path
import pytest
from bot.config import yukle, EksikAyar
from bot.models import Rapor
from tests.yardimci import mail, analiz, TZ

KOK = Path(__file__).resolve().parent.parent
ENV = "GMAIL_ADRES=a@gmail.com\nGMAIL_UYGULAMA_SIFRESI=abcd\nTELEGRAM_TOKEN=t\nTELEGRAM_CHAT_ID=1\n"


def kur(tmp_path, env=ENV):
    shutil.copy(KOK / "config.yaml", tmp_path / "config.yaml")
    shutil.copy(KOK / "ilgi_alanlari.ornek.md", tmp_path / "ilgi_alanlari.ornek.md")
    (tmp_path / "veri").mkdir()
    (tmp_path / "veri" / ".env").write_text(env, encoding="utf-8")
    return tmp_path


def test_yukle_varsayilanlar(tmp_path):
    ayarlar, sirlar, _ = yukle(kur(tmp_path))
    assert ayarlar.rapor_saatleri == ["08:00", "23:00"]
    assert ayarlar.port == 8790
    assert ayarlar.telegram_min_puan == 6
    assert sirlar.gmail_adres == "a@gmail.com"


def test_eksik_sir_hatasi(tmp_path):
    with pytest.raises(EksikAyar) as e:
        yukle(kur(tmp_path, ENV.replace("TELEGRAM_TOKEN=t\n", "")))
    assert "TELEGRAM_TOKEN" in str(e.value)


def test_ilgi_ornekten_duser(tmp_path):
    kok = kur(tmp_path)
    _, _, ilgi = yukle(kok)
    assert ilgi == (kok / "ilgi_alanlari.ornek.md").read_text(encoding="utf-8")
    (kok / "veri" / "ilgi_alanlari.md").write_text("sadece kitap", encoding="utf-8")
    assert yukle(kok)[2] == "sadece kitap"


def test_rapor_kampanyalar_sirali():
    ms = [mail(i) for i in (1, 2, 3)]
    kalemler = [(m, analiz(m, "reklam", True, p)) for m, p in zip(ms, (3, 9, 6))]
    t = datetime(2026, 12, 17, 8, tzinfo=TZ)
    r = Rapor(None, "Sabah raporu", t, t, t, kalemler, [], None)
    assert [a.karlilik_puani for _, a in r.kampanyalar(6)] == [9, 6]
    assert r.sayilar()["reklam"] == 3 and r.sayilar()["acil"] == 0


def test_veri_config_ustune_yazar(tmp_path):  # inceleme #7
    kok = kur(tmp_path)
    (kok / "veri" / "config.yaml").write_text('rapor_saatleri: ["09:30"]\n', encoding="utf-8")
    ayarlar, _, _ = yukle(kok)
    assert ayarlar.rapor_saatleri == ["09:30"] and ayarlar.port == 8790


def test_gecersiz_saat_hatasi(tmp_path):  # inceleme #17 ile aynı yerde, ucuz
    kok = kur(tmp_path)
    (kok / "veri" / "config.yaml").write_text('rapor_saatleri: ["8"]\n', encoding="utf-8")
    with pytest.raises(EksikAyar):
        yukle(kok)
