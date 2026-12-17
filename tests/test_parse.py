from datetime import datetime
from urllib.parse import quote
from bot.fetchers.parse import ayristir
from tests import eml
from tests.yardimci import TZ

T = datetime(2026, 12, 17, 7, 0, tzinfo=TZ)


def ay(ham, uid=1):
    return ayristir(ham, uid, T, govde_limit=4000, toplu_limit=500)


def test_iso8859_9_konu():
    m = ay(eml.ham_baslikla("=?ISO-8859-9?Q?=DE=FDk_=E7anta?=", b"x", "iso-8859-9"))
    assert m.konu == "Şık çanta"


def test_windows1254_govde():
    m = ay(eml.ham_baslikla("x", "Ödeme alındı".encode("cp1254"), "windows-1254"))
    assert "Ödeme" in m.govde


def test_html_duz_metne():
    m = ay(eml.html("<html><style>.a{color:red}</style><script>kotu()</script><p>Merhaba <b>dünya</b></p></html>"))
    assert "Merhaba" in m.govde and "dünya" in m.govde
    assert "kotu()" not in m.govde and "color" not in m.govde and "<p>" not in m.govde


def test_toplu_list_unsubscribe():
    uzun = "kampanya " * 1000
    t = ay(eml.duz(govde=uzun, ek_basliklar={"List-Unsubscribe": "<mailto:u@x>"}))
    assert t.toplu is True and len(t.govde) <= 500
    n = ay(eml.duz(govde=uzun))
    assert n.toplu is False and 500 < len(n.govde) <= 4000


def test_ek_adlari():
    m = ay(eml.ekli())
    assert m.ekler == ["fatura.pdf"]
    assert "GIZLI" not in m.govde and "Faturanız" in m.govde


def test_gmail_link():
    m = ay(eml.duz(mid="<abc+1@x.com>"))
    assert m.id == "<abc+1@x.com>"
    assert m.gmail_link == "https://mail.google.com/mail/u/0/#search/rfc822msgid%3A" + quote("<abc+1@x.com>", safe="")


def test_message_id_yoksa():
    m = ay(eml.duz(mid=None), uid=42)
    assert m.id == "uid-42"


def test_gonderen_ve_tarih():
    m = ay(eml.duz())
    assert "ali@x.com" in m.gonderen and m.tarih == T
