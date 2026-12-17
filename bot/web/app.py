"""Yalnızca bu bilgisayardan (127.0.0.1) açılan rapor arayüzü."""
from __future__ import annotations

import io
import threading
import zipfile
from pathlib import Path
from typing import Callable

from flask import Flask, abort, redirect, render_template, request, send_file, url_for

from bot.config import Ayarlar, Sirlar
from bot.kontrol import maskele
from bot.models import SEVIYE_ADLARI, SEVIYELER
from bot.reporters.telegram import AYLAR, _tarih
from bot.store import Depo

SEVIYE_SIMGE = {"acil": "🔴", "cevap_bekliyor": "✉️", "bilgi": "ℹ️", "reklam": "🗑"}


def _zaman(d) -> str:
    return f"{d.day} {AYLAR[d.month - 1]} {d:%H:%M}" if d else "—"


def uygulama_olustur(depo: Depo, zamanlayici, ayarlar: Ayarlar, sirlar: Sirlar, log_klasoru: Path,
                     kontrol_fn: Callable[[], dict] | None = None) -> Flask:
    app = Flask(__name__)
    app.jinja_env.filters["zaman"] = _zaman
    app.jinja_env.filters["gun"] = _tarih
    yerel = {f"127.0.0.1:{ayarlar.port}", f"localhost:{ayarlar.port}"}
    yerel_origin = {f"http://{h}" for h in yerel}
    son_test: dict = {}

    @app.before_request
    def _koru():
        if request.host not in yerel:
            abort(403)
        if request.method == "POST":
            origin = request.headers.get("Origin")
            if origin and origin not in yerel_origin:
                abort(403)

    def _ortak(**kw):
        return dict(raporlar=depo.rapor_listesi(), seviyeler=SEVIYELER, seviye_adlari=SEVIYE_ADLARI,
                    simge=SEVIYE_SIMGE, min_puan=ayarlar.telegram_min_puan, **kw)

    @app.get("/")
    def ana():
        return render_template("rapor.html", **_ortak(rapor=depo.son_rapor()))

    @app.get("/rapor/<int:rapor_id>")
    def rapor(rapor_id: int):
        r = depo.rapor_getir(rapor_id)
        if r is None:
            abort(404)
        return render_template("rapor.html", **_ortak(rapor=r))

    @app.post("/simdi-calistir")
    def simdi():
        threading.Thread(target=zamanlayici.simdi_calistir, daemon=True).start()
        return redirect(url_for("durum", calisiyor=1))

    @app.get("/durum")
    def durum():
        return render_template("durum.html", **_ortak(
            son=depo.son_rapor(), sonraki=zamanlayici.sonraki_slot(), olaylar=depo.son_olaylar(),
            testler=son_test.get("sonuc"), calisiyor=request.args.get("calisiyor")))

    @app.post("/durum/test")
    def durum_test():
        if kontrol_fn:
            son_test["sonuc"] = kontrol_fn()
        return redirect(url_for("durum"))

    @app.get("/durum/loglar.zip")
    def loglar():
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
            for dosya in sorted(log_klasoru.glob("bot.log*")):
                metin = dosya.read_text(encoding="utf-8", errors="replace")
                z.writestr(dosya.name, maskele(metin, sirlar))
        tampon.seek(0)
        return send_file(tampon, mimetype="application/zip", as_attachment=True,
                         download_name="mail-rapor-loglar.zip")

    return app


def _ornek_sunucu() -> None:
    """python -m bot.web.app --ornek : örnek verilerle arayüzü açar (göz kontrolü için)."""
    import tempfile
    from datetime import datetime, timedelta

    from bot.models import Analiz, Mail, Rapor

    simdi = datetime.now().astimezone()
    t = Path(tempfile.mkdtemp())
    depo = Depo(t / "ornek.db")

    def m(i, gonderen, konu, toplu=False):
        return Mail(f"<o{i}@x>", i, gonderen, konu, simdi - timedelta(hours=i), "", toplu, [],
                    f"https://mail.google.com/mail/u/0/#search/rfc822msgid%3A%3Co{i}%40x%3E")

    def a(mm, seviye, ozet, kampanya=False, puan=None, neden=None, son=None, yap=None):
        return Analiz(mm.id, seviye, kampanya, puan, neden, son, ozet, yap)

    k = [
        (m(1, "Trendyol <kampanya@trendyol.com>", "Kulaklıklarda %40 indirim", True),
         "Sony WH-1000XM5 7.999 TL'ye düştü.", 9, "İlgi listendeki kulaklık, %40 gerçek indirim.", "2026-12-19"),
        (m(2, "THY <kampanya@thy.com>", "Berlin 1.899 TL", True),
         "İstanbul–Berlin gidiş-dönüş 1.899 TL.", 8, "Uçak bileti ilgi alanında, fiyat ortalamanın altında.", "2026-12-24"),
        (m(3, "Hepsiburada <hb@hb.com>", "Kozmetikte %20", True),
         "Kozmetik ürünlerinde %20 indirim.", 2, "Kozmetik ilgi alanında değil.", None),
    ]
    kalemler = [(mm, a(mm, "reklam", oz, True, p, n, s)) for mm, oz, p, n, s in k]
    ac = m(4, "Banka <bildirim@banka.com>", "Kredi kartı son ödeme bugün")
    cv = m(5, "Ayşe Yılmaz <ayse@x.com>", "Yarınki toplantı")
    bi = m(6, "Yurtiçi Kargo <bilgi@yk.com>", "Kargonuz dağıtımda")
    kalemler += [(ac, a(ac, "acil", "Kart borcunun son ödeme günü bugün.", yap="Bugün ödemeyi yap.")),
                 (cv, a(cv, "cevap_bekliyor", "Yarın 10:00 toplantı için uygunluğunu soruyor.", yap="Ayşe'ye cevap ver.")),
                 (bi, a(bi, "bilgi", "Siparişin bugün teslim edilecek."))]
    kalemler += [(mm, a(mm, "reklam", "Haftalık bülten.")) for mm in (m(i, f"Bülten {i} <b@b.com>", f"Bülten {i}", True) for i in range(7, 12))]
    depo.rapor_kaydet(Rapor(None, "Sabah raporu", simdi - timedelta(hours=9), simdi, simdi, kalemler,
                            [m(20, "x@y.com", "Okunamayan mail")], None), None)

    class Z:
        def simdi_calistir(self):
            pass

        def sonraki_slot(self):
            return simdi + timedelta(hours=3)

    ayarlar = Ayarlar()
    app = uygulama_olustur(depo, Z(), ayarlar, Sirlar("a", "b", "c", "d"), t,
                           kontrol_fn=lambda: {"gmail": (True, "Çalışıyor"), "claude": (True, "Çalışıyor"),
                                               "telegram": (False, "Telegram bot token'ı geçersiz")})
    app.run(host="127.0.0.1", port=ayarlar.port)


if __name__ == "__main__":
    _ornek_sunucu()
