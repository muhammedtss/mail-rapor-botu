from bot.config import Sirlar
from bot.kontrol import hepsini_test_et, maskele, main


def test_hepsini_test_et_sonuclar():
    def patla():
        raise RuntimeError("Gmail girişi reddedildi")
    sonuc = hepsini_test_et({"gmail": patla, "claude": lambda: None})
    assert sonuc == {"gmail": (False, "Gmail girişi reddedildi"), "claude": (True, "Çalışıyor")}


def test_kontrol_cikis_kodu(capsys):
    def patla():
        raise RuntimeError("olmadı")
    assert main(["hepsi"], testciler={"gmail": lambda: None, "telegram": patla}) == 1
    cikti = capsys.readouterr().out
    assert "✔ gmail" in cikti and "✘ telegram: olmadı" in cikti
    assert main(["gmail"], testciler={"gmail": lambda: None, "telegram": patla}) == 0


def test_maskele():
    s = Sirlar("a@gmail.com", "abcd efgh ijkl mnop", "123:TOKEN", "42")
    m = maskele("sifre=abcd efgh ijkl mnop ve abcdefghijklmnop url=/bot123:TOKEN/x", s)
    assert "abcd" not in m and "TOKEN" not in m and m.count("***") == 3
