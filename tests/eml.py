"""Testler için ham RFC822 mail üretir."""
from email.message import EmailMessage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication


def duz(konu="Merhaba", govde="Selam", mid="<a1@x>", ek_basliklar=None) -> bytes:
    m = EmailMessage()
    m["From"] = "Ali Veli <ali@x.com>"
    m["Subject"] = konu
    if mid:
        m["Message-ID"] = mid
    for k, v in (ek_basliklar or {}).items():
        m[k] = v
    m.set_content(govde)
    return m.as_bytes()


def ham_baslikla(konu_ham: str, govde_bytes: bytes, charset: str) -> bytes:
    return (b"From: x@y.com\r\nSubject: " + konu_ham.encode() + b"\r\nMessage-ID: <k@x>\r\n"
            b"Content-Type: text/plain; charset=" + charset.encode() + b"\r\n"
            b"Content-Transfer-Encoding: 8bit\r\n\r\n" + govde_bytes)


def html(govde_html: str) -> bytes:
    m = EmailMessage()
    m["From"] = "x@y.com"; m["Subject"] = "html"; m["Message-ID"] = "<h@x>"
    m.set_content(govde_html, subtype="html")
    return m.as_bytes()


def ekli() -> bytes:
    m = MIMEMultipart()
    m["From"] = "x@y.com"; m["Subject"] = "Fatura"; m["Message-ID"] = "<e@x>"
    m.attach(MIMEText("Faturanız ektedir.", "plain", "utf-8"))
    ek = MIMEApplication(b"%PDF-GIZLI-ICERIK", Name="fatura.pdf")
    ek["Content-Disposition"] = 'attachment; filename="fatura.pdf"'
    m.attach(ek)
    return m.as_bytes()
