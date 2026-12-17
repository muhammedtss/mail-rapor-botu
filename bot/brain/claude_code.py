"""Claude Code CLI'yi başsız modda, HİÇBİR ARAÇ OLMADAN çağıran beyin."""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

from bot.brain import ClaudeHatasi, ClaudeLimitHatasi
from bot.brain.prompt import ANALIZ_SEMASI, istem_olustur
from bot.models import SEVIYELER, Analiz, Mail

log = logging.getLogger(__name__)

_LIMIT = ("usage limit", "rate limit", "limit reached", "limit will reset", "too many requests")
_GIRIS = ("/login", "not logged in", "invalid api key", "please log in", "authentication")


def claude_yolu() -> str | None:
    adaylar = [shutil.which("claude"), str(Path.home() / ".local" / "bin" / "claude.exe")]
    for yol in adaylar:
        if yol and Path(yol).exists() and (sys.platform != "win32" or yol.lower().endswith(".exe")):
            return yol
    return None


def _gercek_calistir(cmd: list[str], girdi: str, cwd: Path) -> subprocess.CompletedProcess:
    bayrak = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    return subprocess.run(cmd, input=girdi, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=cwd, timeout=300, creationflags=bayrak)


class _Bozuk(Exception):
    pass


class ClaudeCodeBeyin:
    def __init__(self, model: str, grup_boyutu: int,
                 calistir: Callable[[list[str], str, Path], subprocess.CompletedProcess] = _gercek_calistir,
                 claude_yolu_fn: Callable[[], str | None] = claude_yolu):
        self.model = model
        self.grup_boyutu = max(1, grup_boyutu)
        self.calistir = calistir
        self.claude_yolu_fn = claude_yolu_fn

    def _komut(self, exe: str) -> list[str]:
        return [exe, "-p", "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
                "--output-format", "json", "--json-schema", json.dumps(ANALIZ_SEMASI),
                "--model", self.model]

    def _exe(self) -> str:
        exe = self.claude_yolu_fn()
        if not exe:
            raise ClaudeHatasi("Claude Code bulunamadı. KURULUM.md'deki Claude Code adımını uygulayın.")
        return exe

    def _cagir(self, exe: str, istem: str) -> dict:
        with tempfile.TemporaryDirectory(prefix="mailbot-") as bos:
            try:
                sonuc = self.calistir(self._komut(exe), istem, Path(bos))
            except subprocess.TimeoutExpired as e:
                raise _Bozuk("zaman aşımı") from e
            except OSError as e:
                raise ClaudeHatasi(f"Claude Code çalıştırılamadı: {e}") from e
        try:
            veri = json.loads(sonuc.stdout)
        except (json.JSONDecodeError, TypeError):
            self._hata_sinifla(f"{sonuc.stdout}\n{sonuc.stderr}", None)
            raise _Bozuk(f"JSON olmayan çıktı (kod {sonuc.returncode})")
        if veri.get("is_error"):
            self._hata_sinifla(f"{veri.get('result', '')}\n{sonuc.stderr}", veri.get("api_error_status"))
            raise _Bozuk(str(veri.get("result", ""))[:200])
        cikti = veri.get("structured_output")
        if not isinstance(cikti, dict) or not isinstance(cikti.get("analizler"), list):
            raise _Bozuk("structured_output yok")
        return cikti

    @staticmethod
    def _hata_sinifla(metin: str, durum) -> None:
        kucuk = (metin or "").lower()
        if durum == 429 or any(k in kucuk for k in _LIMIT):
            raise ClaudeLimitHatasi("Claude kullanım limiti dolu")
        if durum in (401, 403) or any(k in kucuk for k in _GIRIS):
            raise ClaudeHatasi("Claude Code'a giriş yapılmamış. Bir kez 'claude' yazıp hesabınızla giriş yapın.")

    def baglanti_testi(self) -> None:
        exe = self._exe()
        try:
            self._cagir(exe, "Bağlantı testi: analizler listesini boş döndür.")
        except _Bozuk as e:
            raise ClaudeHatasi(f"Claude Code beklenen yanıtı vermedi: {e}") from e

    def analiz_et(self, mailler: list[Mail], ilgi: str) -> tuple[list[Analiz], list[Mail]]:
        if not mailler:
            return [], []
        exe = self._exe()
        analizler: list[Analiz] = []
        basarisiz: list[Mail] = []
        for i in range(0, len(mailler), self.grup_boyutu):
            grup = mailler[i:i + self.grup_boyutu]
            try:
                a, b = self._grup(exe, grup, ilgi)
            except ClaudeLimitHatasi as e:
                e.analizler = analizler
                raise
            analizler += a
            basarisiz += b
        return analizler, basarisiz

    def _grup(self, exe: str, grup: list[Mail], ilgi: str) -> tuple[list[Analiz], list[Mail]]:
        istem, eslesme = istem_olustur(grup, ilgi)
        for deneme in range(2):
            try:
                cikti = self._cagir(exe, istem)
                break
            except _Bozuk as e:
                log.warning("Claude yanıtı kullanılamadı (deneme %d): %s", deneme + 1, e)
        else:
            return [], list(grup)
        bulunan: dict[str, Analiz] = {}
        for k in cikti["analizler"]:
            mail_id = eslesme.get(str(k.get("id")))
            if not mail_id or mail_id in bulunan or k.get("seviye") not in SEVIYELER:
                continue
            kampanya = bool(k.get("kampanya_mi"))
            puan = k.get("karlilik_puani") if kampanya else None
            if kampanya:
                puan = max(0, min(10, puan)) if isinstance(puan, int) and not isinstance(puan, bool) else 0
            bulunan[mail_id] = Analiz(
                mail_id=mail_id, seviye=k["seviye"], kampanya_mi=kampanya, karlilik_puani=puan,
                karlilik_nedeni=k.get("karlilik_nedeni") if kampanya else None,
                son_tarih=k.get("son_tarih"), ozet=str(k.get("ozet") or ""), yapilacak=k.get("yapilacak"))
        analizler = [bulunan[m.id] for m in grup if m.id in bulunan]
        return analizler, [m for m in grup if m.id not in bulunan]
