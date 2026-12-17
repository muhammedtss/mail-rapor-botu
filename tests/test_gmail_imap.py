import imaplib
from datetime import datetime, timedelta
import pytest
from bot.fetchers.gmail_imap import GmailImap, MailGirisHatasi, MailAgHatasi
from tests import eml
from tests.yardimci import TZ


class SahteImap:
    def __init__(self, mailler, login_hatasi=None):
        self.mailler = mailler  # uid -> (internaldate str, raw)
        self.cagrilar = []
        self.login_hatasi = login_hatasi

    def login(self, a, s):
        self.cagrilar.append(("login",))
        if self.login_hatasi:
            raise self.login_hatasi
        return "OK", [b""]

    def select(self, kutu="INBOX", readonly=False):
        self.cagrilar.append(("select", kutu, readonly))
        return "OK", [b"3"]

    def uid(self, komut, *args):
        self.cagrilar.append(("uid", komut) + args)
        if komut.upper() == "SEARCH":
            return "OK", [" ".join(str(u) for u in self.mailler).encode()]
        if komut.upper() == "FETCH":
            veri = []
            for u in args[0].decode().split(","):
                tarih, ham = self.mailler[int(u)]
                veri.append((f'{u} (UID {u} INTERNALDATE "{tarih}" BODY[] {{{len(ham)}}}'.encode(), ham))
                veri.append(b")")
            return "OK", veri
        raise AssertionError(komut)

    def logout(self):
        return "BYE", []

    def list(self, *a):  # salt okunur; Tüm Postalar yok → INBOX
        self.cagrilar.append(("list",))
        return "OK", [b'(\\HasNoChildren) "/" "INBOX"']

    def __getattr__(self, ad):  # store/copy/expunge vb. yasak
        def yasak(*a, **k):
            self.cagrilar.append(("YASAK", ad))
        return yasak


def kaynak(sahte):
    return GmailImap("a@gmail.com", "sifre", 4000, 500, imap_fabrika=lambda: sahte)


SINCE = datetime(2026, 12, 17, 0, 0, tzinfo=TZ)


def test_imap_salt_okunur():
    s = SahteImap({5: ("17-Dec-2026 07:00:00 +0300", eml.duz())})
    mailler = kaynak(s).yeni_mailler(SINCE)
    assert len(mailler) == 1
    assert ("select", "INBOX", True) in s.cagrilar
    fetch = [c for c in s.cagrilar if c[:2] == ("uid", "FETCH")][0]
    assert "BODY.PEEK[]" in str(fetch[3])
    assert not [c for c in s.cagrilar if c[0] == "YASAK"]


def test_imap_since_filtresi():
    s = SahteImap({5: ("16-Dec-2026 23:00:00 +0300", eml.duz(mid="<eski@x>")),
                   6: ("17-Dec-2026 07:00:00 +0300", eml.duz(mid="<yeni@x>"))})
    ids = [m.id for m in kaynak(s).yeni_mailler(SINCE)]
    assert ids == ["<yeni@x>"]
    search = [c for c in s.cagrilar if c[:2] == ("uid", "SEARCH")][0]
    assert "16-Dec-2026" in " ".join(str(x) for x in search)


def test_imap_bos_kutu():
    assert kaynak(SahteImap({})).yeni_mailler(SINCE) == []


def test_imap_giris_hatasi():
    s = SahteImap({}, login_hatasi=imaplib.IMAP4.error("AUTHENTICATIONFAILED"))
    with pytest.raises(MailGirisHatasi):
        kaynak(s).yeni_mailler(SINCE)


def test_imap_ag_hatasi():
    def patla():
        raise OSError("ağ yok")
    with pytest.raises(MailAgHatasi):
        GmailImap("a", "b", 4000, 500, imap_fabrika=patla).yeni_mailler(SINCE)


class TumPostaImap(SahteImap):
    def __init__(self, mailler, liste):
        super().__init__(mailler)
        self.liste = liste

    def list(self, *a):
        self.cagrilar.append(("list",))
        return "OK", self.liste


def test_tum_postalar_okunur():  # inceleme #3
    s = TumPostaImap({5: ("17-Dec-2026 07:00:00 +0300", eml.duz())},
                     [b'(\\HasNoChildren) "/" "INBOX"', b'(\\All \\HasNoChildren) "/" "[Gmail]/T&APw-m Postalar"'])
    kaynak(s).yeni_mailler(SINCE)
    assert ("select", '"[Gmail]/T&APw-m Postalar"', True) in s.cagrilar
    search = [c for c in s.cagrilar if c[:2] == ("uid", "SEARCH")][0]
    metin = " ".join(str(x) for x in search)
    assert "X-GM-RAW" in metin and "-in:sent" in metin and "-in:drafts" in metin


def test_tum_postalar_yoksa_inbox():
    s = TumPostaImap({}, [b'(\\HasNoChildren) "/" "INBOX"'])
    kaynak(s).yeni_mailler(SINCE)
    assert ("select", "INBOX", True) in s.cagrilar


def test_bozuk_mail_digerlerini_durdurmaz(monkeypatch):  # inceleme #4
    import bot.fetchers.gmail_imap as g
    gercek = g.ayristir

    def bazen_patla(ham, uid, *a, **k):
        if uid == 5:
            raise ValueError("bozuk başlık")
        return gercek(ham, uid, *a, **k)
    monkeypatch.setattr(g, "ayristir", bazen_patla)
    s = SahteImap({5: ("17-Dec-2026 07:00:00 +0300", eml.duz(mid="<b@x>")),
                   6: ("17-Dec-2026 07:00:00 +0300", eml.duz(mid="<i@x>"))})
    mailler = kaynak(s).yeni_mailler(SINCE)
    assert [m.uid for m in mailler] == [5, 6]
    assert mailler[0].konu == "(okunamayan mail)" and mailler[1].id == "<i@x>"
