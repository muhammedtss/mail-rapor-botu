import io
import zipfile
from datetime import datetime
import pytest
from bot.config import Ayarlar, Sirlar
from bot.models import Rapor
from bot.store import Depo
from bot.web.app import uygulama_olustur
from tests.yardimci import mail, analiz, TZ

T = datetime(2026, 12, 17, 8, 0, tzinfo=TZ)
SIR = Sirlar("a@gmail.com", "gizlisifre", "123:TOK", "42")
YEREL = "http://127.0.0.1:8790"


class SahteZ:
    def __init__(self):
        self.calisti = 0

    def simdi_calistir(self):
        self.calisti += 1

    def sonraki_slot(self):
        return datetime(2026, 12, 17, 23, 0, tzinfo=TZ)


@pytest.fixture
def ortam(tmp_path):
    depo = Depo(tmp_path / "d.db")
    logs = tmp_path / "logs"; logs.mkdir()
    z = SahteZ()
    app = uygulama_olustur(depo, z, Ayarlar(), SIR, logs, kontrol_fn=lambda: {"gmail": (True, "Çalışıyor")})
    app.testing = True
    return app.test_client(), depo, z, logs


def get(c, yol, **kw):
    return c.get(yol, base_url=YEREL, **kw)


def ornek_rapor(depo, **mailler):
    k1 = mail(1, konu="Kulaklık kampanyası", gonderen="Trendyol <t@t.com>")
    k2 = mail(2, konu="Uçak bileti fırsatı")
    a1 = mail(3, konu="Fatura son ödeme bugün")
    r = [mail(i, konu=f"Bülten {i}") for i in range(10, 15)]
    kalemler = [(k1, analiz(k1, "reklam", True, 6)), (k2, analiz(k2, "reklam", True, 9)),
                (a1, analiz(a1, "acil"))] + [(m, analiz(m, "reklam")) for m in r]
    return depo.rapor_kaydet(Rapor(None, "Sabah raporu", T, T, T, kalemler, [mail(99, konu="Bozuk mail")], None), T)


def test_ana_sayfa_kampanyalar_ustte(ortam):
    c, depo, *_ = ortam
    ornek_rapor(depo)
    html = get(c, "/").get_data(as_text=True)
    assert html.index("Kârlı kampanyalar") < html.index("Acil")
    assert html.index("Uçak bileti fırsatı") < html.index("Kulaklık kampanyası")
    assert "Bozuk mail" in html


def test_seviye_tumunu_goster(ortam):
    c, depo, *_ = ortam
    ornek_rapor(depo)
    html = get(c, "/").get_data(as_text=True)
    bolum = html[html.index('id="seviye-reklam"'):]
    detay = bolum[bolum.index("<details"):bolum.index("</details>")]
    for i in range(10, 15):
        assert f"Bülten {i}" in detay


def test_rapor_sayfasi_ve_404(ortam):
    c, depo, *_ = ortam
    rid = ornek_rapor(depo)
    assert get(c, f"/rapor/{rid}").status_code == 200
    assert get(c, "/rapor/999").status_code == 404


def test_html_kacis(ortam):
    c, depo, *_ = ortam
    m = mail(1, konu="<script>alert(1)</script>")
    depo.rapor_kaydet(Rapor(None, "x", T, T, T, [(m, analiz(m, "acil"))], [], None), None)
    html = get(c, "/").get_data(as_text=True)
    assert "&lt;script&gt;" in html and "<script>alert" not in html


def test_rapor_yok_mesaji(ortam):
    c, *_ = ortam
    html = get(c, "/").get_data(as_text=True)
    assert "Henüz rapor yok" in html and "Şimdi rapor üret" in html


def test_yabanci_host_403(ortam):
    c, *_ = ortam
    assert c.get("/", base_url="http://evil.com").status_code == 403


def test_yabanci_origin_post_403(ortam):
    c, _, z, _ = ortam
    r = c.post("/simdi-calistir", base_url=YEREL, headers={"Origin": "http://evil.com"})
    assert r.status_code == 403 and z.calisti == 0


def test_simdi_calistir(ortam):
    c, _, z, _ = ortam
    r = c.post("/simdi-calistir", base_url=YEREL, headers={"Origin": YEREL})
    assert r.status_code == 302
    import time
    for _ in range(50):
        if z.calisti:
            break
        time.sleep(0.02)
    assert z.calisti == 1


def test_durum_sayfasi_ve_test(ortam):
    c, depo, *_ = ortam
    depo.olay_kaydet("hata", "Gmail girişi reddedildi")
    html = get(c, "/durum").get_data(as_text=True)
    assert "Gmail girişi reddedildi" in html and "23:00" in html
    html = c.post("/durum/test", base_url=YEREL, follow_redirects=True).get_data(as_text=True)
    assert "Çalışıyor" in html


def test_log_disa_aktarim_maskeli(ortam):
    c, _, _, logs = ortam
    (logs / "bot.log").write_text("giriş sifre=gizlisifre token 123:TOK\n", encoding="utf-8")
    r = get(c, "/durum/loglar.zip")
    z = zipfile.ZipFile(io.BytesIO(r.data))
    icerik = z.read("bot.log").decode("utf-8")
    assert "gizlisifre" not in icerik and "123:TOK" not in icerik and "***" in icerik


def test_son_tarih_turkce(ortam):
    c, depo, *_ = ortam
    m = mail(1)
    depo.rapor_kaydet(Rapor(None, "x", T, T, T, [(m, analiz(m, "reklam", True, 9, son_tarih="2026-12-19"))], [], None), None)
    assert "Son gün: 19 Aralık" in get(c, "/").get_data(as_text=True)


def test_puansiz_kampanya_sayfayi_bozmaz(ortam):  # inceleme #2
    c, depo, *_ = ortam
    m = mail(1)
    depo.rapor_kaydet(Rapor(None, "x", T, T, T, [(m, analiz(m, "reklam", True, None))], [], None), None)
    assert get(c, "/").status_code == 200
