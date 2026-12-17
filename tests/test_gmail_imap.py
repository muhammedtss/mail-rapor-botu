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
