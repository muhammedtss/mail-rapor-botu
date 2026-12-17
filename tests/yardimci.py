from datetime import datetime, timezone, timedelta
from bot.models import Mail, Analiz

TZ = timezone(timedelta(hours=3))


def mail(i: int = 1, **kw) -> Mail:
    d = dict(id=f"<m{i}@x>", uid=i, gonderen=f"gonderen{i}@x.com", konu=f"Konu {i}",
             tarih=datetime(2026, 12, 17, 7, 0, tzinfo=TZ), govde=f"govde {i}", toplu=False,
             ekler=[], gmail_link=f"https://mail.google.com/x{i}")
    d.update(kw)
    return Mail(**d)


def analiz(m: Mail, seviye="bilgi", kampanya=False, puan=None, **kw) -> Analiz:
    d = dict(mail_id=m.id, seviye=seviye, kampanya_mi=kampanya, karlilik_puani=puan,
             karlilik_nedeni="neden" if kampanya else None, son_tarih=None,
             ozet=f"ozet {m.konu}", yapilacak=None)
    d.update(kw)
    return Analiz(**d)
