"""SQLite deposu: raporlar, görülen mailler, olaylar."""
from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from bot.models import Analiz, Mail, Rapor

_SEMA = """
CREATE TABLE IF NOT EXISTS raporlar (
  id INTEGER PRIMARY KEY AUTOINCREMENT, baslik TEXT, baslangic TEXT, bitis TEXT,
  olusturma TEXT, hata TEXT, slot TEXT);
CREATE TABLE IF NOT EXISTS kalemler (rapor_id INTEGER, sira INTEGER, mail TEXT, analiz TEXT);
CREATE TABLE IF NOT EXISTS basarisizlar (rapor_id INTEGER, sira INTEGER, mail TEXT);
CREATE TABLE IF NOT EXISTS gorulen (mail_id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS onbellek (mail_id TEXT PRIMARY KEY, analiz TEXT);
CREATE TABLE IF NOT EXISTS olaylar (id INTEGER PRIMARY KEY AUTOINCREMENT, zaman TEXT, tur TEXT, mesaj TEXT);
"""


def _mail_json(m: Mail) -> str:
    d = asdict(m)
    d["tarih"] = m.tarih.isoformat()
    return json.dumps(d, ensure_ascii=False)


def _mail_coz(s: str) -> Mail:
    d = json.loads(s)
    d["tarih"] = datetime.fromisoformat(d["tarih"])
    return Mail(**d)


def _t(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s) if s else None


class Depo:
    def __init__(self, yol: Path):
        yol.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(yol), check_same_thread=False)
        self._kilit = threading.Lock()
        with self._kilit:
            self._db.executescript(_SEMA)

    def kapat(self) -> None:
        with self._kilit:
            self._db.close()

    def gorulmus_mu(self, mail_id: str) -> bool:
        with self._kilit:
            return self._db.execute("SELECT 1 FROM gorulen WHERE mail_id=?", (mail_id,)).fetchone() is not None

    def rapor_kaydet(self, rapor: Rapor, slot: datetime | None) -> int:
        with self._kilit, self._db:
            c = self._db.execute(
                "INSERT INTO raporlar (baslik, baslangic, bitis, olusturma, hata, slot) VALUES (?,?,?,?,?,?)",
                (rapor.baslik, rapor.baslangic.isoformat(), rapor.bitis.isoformat(),
                 rapor.olusturma.isoformat(), rapor.hata, slot.isoformat() if slot else None))
            rid = c.lastrowid
            for i, (m, a) in enumerate(rapor.kalemler):
                self._db.execute("INSERT INTO kalemler VALUES (?,?,?,?)",
                                 (rid, i, _mail_json(m), json.dumps(asdict(a), ensure_ascii=False)))
                self._db.execute("INSERT OR IGNORE INTO gorulen VALUES (?)", (m.id,))
                self._db.execute("DELETE FROM onbellek WHERE mail_id=?", (m.id,))
            for i, m in enumerate(rapor.basarisiz):
                self._db.execute("INSERT INTO basarisizlar VALUES (?,?,?)", (rid, i, _mail_json(m)))
        rapor.id = rid
        return rid

    def rapor_getir(self, rapor_id: int) -> Rapor | None:
        with self._kilit:
            satir = self._db.execute(
                "SELECT id, baslik, baslangic, bitis, olusturma, hata FROM raporlar WHERE id=?",
                (rapor_id,)).fetchone()
            if not satir:
                return None
            kalemler = [(_mail_coz(m), Analiz(**json.loads(a))) for m, a in self._db.execute(
                "SELECT mail, analiz FROM kalemler WHERE rapor_id=? ORDER BY sira", (rapor_id,))]
            basarisiz = [_mail_coz(m) for (m,) in self._db.execute(
                "SELECT mail FROM basarisizlar WHERE rapor_id=? ORDER BY sira", (rapor_id,))]
        return Rapor(satir[0], satir[1], _t(satir[2]), _t(satir[3]), _t(satir[4]), kalemler, basarisiz, satir[5])

    def _tek(self, sorgu: str):
        with self._kilit:
            satir = self._db.execute(sorgu).fetchone()
        return satir[0] if satir else None

    def son_rapor(self) -> Rapor | None:
        rid = self._tek("SELECT MAX(id) FROM raporlar")
        return self.rapor_getir(rid) if rid else None

    def rapor_listesi(self, limit: int = 60) -> list[tuple[int, str, datetime]]:
        with self._kilit:
            satirlar = self._db.execute(
                "SELECT id, baslik, olusturma FROM raporlar ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [(i, b, _t(o)) for i, b, o in satirlar]

    def son_bitis(self) -> datetime | None:
        return _t(self._tek("SELECT bitis FROM raporlar ORDER BY id DESC LIMIT 1"))

    def son_tamamlanan_slot(self) -> datetime | None:
        with self._kilit:
            slotlar = [r[0] for r in self._db.execute("SELECT slot FROM raporlar WHERE slot IS NOT NULL")]
        return max((_t(s) for s in slotlar), default=None)

    def onbellege_yaz(self, analizler: list[Analiz]) -> None:
        with self._kilit, self._db:
            for a in analizler:
                self._db.execute("INSERT OR REPLACE INTO onbellek VALUES (?,?)",
                                 (a.mail_id, json.dumps(asdict(a), ensure_ascii=False)))

    def onbellekten_al(self, mail_idler: list[str]) -> dict[str, Analiz]:
        with self._kilit:
            sonuc = {}
            for mid in mail_idler:
                satir = self._db.execute("SELECT analiz FROM onbellek WHERE mail_id=?", (mid,)).fetchone()
                if satir:
                    sonuc[mid] = Analiz(**json.loads(satir[0]))
            return sonuc

    def olay_kaydet(self, tur: str, mesaj: str) -> None:
        with self._kilit, self._db:
            self._db.execute("INSERT INTO olaylar (zaman, tur, mesaj) VALUES (?,?,?)",
                             (datetime.now().astimezone().isoformat(), tur, mesaj))

    def son_olaylar(self, limit: int = 20) -> list[tuple[datetime, str, str]]:
        with self._kilit:
            satirlar = self._db.execute(
                "SELECT zaman, tur, mesaj FROM olaylar ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [(_t(z), t, m) for z, t, m in satirlar]
