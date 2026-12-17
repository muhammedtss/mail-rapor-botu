from datetime import datetime
import pytest
from bot.models import Rapor
from bot.reporters import BildirimHatasi
from bot.reporters.telegram import TelegramBildirici, rapor_ozeti, chat_id_bul
from tests.yardimci import mail, analiz, TZ

T = datetime(2026, 12, 17, 8, 0, tzinfo=TZ)


def rapor(kalemler, basarisiz=()):
    return Rapor(1, "Sabah raporu", T, T, T, kalemler, list(basarisiz), None)


def test_ozet_bicimi():
    m1 = mail(1, gonderen="Trendyol <kampanya@trendyol.com>")
    m2 = mail(2, gonderen="thy@thy.com")
    m3 = mail(3)
    r = rapor([(m1, analiz(m1, "reklam", True, 9, ozet="Kulaklıkta %40", son_tarih="2026-12-19")),
               (m2, analiz(m2, "reklam", True, 7, ozet="Berlin 1.899 TL")),
               (m3, analiz(m3, "acil"))], [mail(4)])
    assert rapor_ozeti(r, 6) == (
        "📬 Sabah raporu — 17 Aralık 08:00\n"
        "💰 2 kârlı kampanya\n"
        " • Trendyol: Kulaklıkta %40 (son gün 19 Aralık) — 9/10\n"
        " • thy.com: Berlin 1.899 TL — 7/10\n"
        "🔴 Acil: 1   ✉️ Cevap bekliyor: 0   ℹ️ Bilgi: 0   🗑 Reklam: 2\n"
        "⚠️ 1 mail analiz edilemedi\n"
        'Tam rapor: bilgisayardaki "Mail Raporu"')


def test_esik_alti_kampanya_yok():
    m = mail(1)
    metin = rapor_ozeti(rapor([(m, analiz(m, "reklam", True, 5))]), 6)
    assert "💰 Bugün kayda değer kampanya yok" in metin and "5/10" not in metin


def test_ozette_govde_yok():
    m = mail(1, govde="GIZLI-GOVDE-123")
    assert "GIZLI-GOVDE-123" not in rapor_ozeti(rapor([(m, analiz(m, "reklam", True, 9))]), 6)


def test_4096_sinir():
    ms = [mail(i) for i in range(60)]
    r = rapor([(m, analiz(m, "reklam", True, 9, ozet="x" * 200)) for m in ms])
    metin = rapor_ozeti(r, 6)
    assert len(metin) <= 4096
    assert any(s.startswith(" …ve ") and "kampanya daha" in s for s in metin.splitlines())
    assert metin.endswith('Tam rapor: bilgisayardaki "Mail Raporu"')


class Yanit:
    def __init__(self, kod, veri):
        self.status_code = kod
        self._veri = veri

    def json(self):
        return self._veri


class Oturum:
    def __init__(self, yanit):
        self.yanit = yanit
        self.istekler = []

    def post(self, url, json=None, timeout=None):
        self.istekler.append((url, json))
        return self.yanit

    def get(self, url, params=None, timeout=None):
        self.istekler.append((url, params))
        return self.yanit


def test_gonder_basarili():
    o = Oturum(Yanit(200, {"ok": True}))
    TelegramBildirici("TOK", "42", oturum=o).gonder("merhaba")
    url, govde = o.istekler[0]
    assert url.endswith("/botTOK/sendMessage") and govde["chat_id"] == "42" and govde["text"] == "merhaba"


def test_gonder_hata():
    with pytest.raises(BildirimHatasi):
        TelegramBildirici("TOK", "42", oturum=Oturum(Yanit(401, {"ok": False}))).gonder("x")


def test_chat_id_bul():
    o = Oturum(Yanit(200, {"ok": True, "result": [
        {"message": {"chat": {"id": 11}, "text": "selam"}},
        {"message": {"chat": {"id": 22}, "text": "/start"}}]}))
    assert chat_id_bul("TOK", oturum=o) == "22"
    assert chat_id_bul("TOK", oturum=Oturum(Yanit(200, {"ok": True, "result": []}))) is None


class BozukYanit(Yanit):
    def json(self):
        raise ValueError("json değil")


def test_json_olmayan_yanit_bildirim_hatasi():  # inceleme #9
    with pytest.raises(BildirimHatasi):
        TelegramBildirici("TOK", "42", oturum=Oturum(BozukYanit(200, None))).gonder("x")
