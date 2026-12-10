#!/usr/bin/env python3
"""
UltraEdge v7.0 — Full Antigravity-Class Autonomous AI (Cloud + Mac App + Trading VPS + USB ADB).
Pure Python 3 stdlib (~24 MB RAM):
  - Full-Power Cloud VPS Control: /root/delta-exchange-mcp, /root/delta-account-2,
    /root/fyers-trading-mcp, /root/my-agent (180s Python backtests + systemd deploy + auto-healer aware)
  - Real-time Live Trading Overview (Delta 1 CROWN-C1, Delta 2 CROWN-C1, Fyers TITAN CROWN-2 Options + 7 Services)
  - Direct Mac Desktop + USB Android (ADB) Bug-Fixing Tools (when running via UltraEdge AI.app on Mac)
  - Validated OpenRouter Multi-Brain Chain (DeepSeek V4.1 Flash/Pro, GPT-5.6 Luna, Gemini 3.8 Flash, Claude Sonnet 5.5 + Free Fallback)
"""

from __future__ import annotations

import asyncio
import base64
import difflib
import gzip
import hashlib
import hmac
import html
import json
import mimetypes
import os
import queue
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

IST = timezone(timedelta(hours=5, minutes=30))
APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
UI_VERSION = "10.0.0"

_MAC_ENV_PATH = Path.home() / ".ultraedge_mac.env"
if _MAC_ENV_PATH.is_file():
    try:
        for _ln in _MAC_ENV_PATH.read_text(errors="ignore").splitlines():
            _s = _ln.strip()
            if _s and not _s.startswith("#") and "=" in _s:
                _k, _v = _s.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip().strip("'\""))
    except Exception:
        pass

WORKSPACE_DIR = Path(os.environ.get("MY_AGENT_WORKSPACE", str(APP_DIR / "workspace"))).resolve()
DB_PATH = Path(os.environ.get("MY_AGENT_DB", str(APP_DIR / "my_agent.db"))).resolve()

ALLOWED_EXTRA_ROOTS = [
    Path("/root/delta-exchange-mcp").resolve(),
    Path("/root/delta-account-2").resolve(),
    Path("/root/fyers-trading-mcp").resolve(),
    Path("/root/my-agent").resolve(),
]

AVAILABLE_MODELS = [
    {"id": "meta/muse-ember-1.1:free", "label": "Muse Ember 1.1 (Free Fast)"},
    {"id": "nvidia/nemotron-3.5-lightning:free", "label": "Nemotron 3.5 Lightning (Free Fast)"},
    {"id": "nvidia/nemotron-3.5-super-vl:free", "label": "UltraEdge Vision (Free)"},
    {"id": "google/gemma-4-31b-it:free", "label": "Gemma 4 31B (Free)"},
    {"id": "nvidia/nemotron-3-ultra-550b-a55b:free", "label": "UltraEdge 550B (Deep Free)"},
    {"id": "openrouter/free", "label": "UltraEdge Auto (Free)"},
    {"id": "google/gemini-4-hydrogen", "label": "Gemini 4 Hydrogen (Paid)"},
    {"id": "google/gemini-4-neon", "label": "Gemini 4 Neon (Paid)"},
    {"id": "google/gemini-3.8-flash", "label": "Gemini 3.8 Flash (Paid)"},
    {"id": "anthropic/claude-sonnet-5.5", "label": "Claude Sonnet 5.5 (Paid)"},
    {"id": "deepseek/deepseek-v4-pro-0813", "label": "DeepSeek V4 Pro (Paid)"},
    {"id": "openai/gpt-5.6-luna-pro", "label": "GPT-5.6 Luna Pro (Paid)"},
    {"id": "deepseek/deepseek-v4.1-flash", "label": "DeepSeek V4.1 Flash (Paid)"},
]
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
FALLBACK_MODELS = [
    "deepseek/deepseek-v4.1-flash",
    "google/gemini-3.8-flash",
    "google/gemini-4-hydrogen",
    "anthropic/claude-sonnet-5.5",
    "openai/gpt-5.6-luna-pro",
    "deepseek/deepseek-v4-pro-0813",
    "nvidia/nemotron-3.5-lightning:free",
    "meta/muse-ember-1.1:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "openrouter/free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "google/gemma-4-31b-it:free",
]

DANGEROUS_SHELL_PATTERNS = [
    r"\brm\s+-rf\s+/\s*$",
    r"\brm\s+-rf\s+/\b",
    r"\bmkfs\b",
    r"\bdd\s+if=",
    r"\bshutdown\b",
    r"\breboot\b",
    r"\bpoweroff\b",
    r":\(\)\s*\{",
]


def load_env_file(paths: list[Path]) -> dict[str, str]:
    env: dict[str, str] = {}
    for p in paths:
        try:
            if p.exists():
                for line in p.read_text(errors="ignore").splitlines():
                    s = line.strip()
                    if s and not s.startswith("#") and "=" in s:
                        k, v = s.split("=", 1)
                        env.setdefault(k.strip(), v.strip().strip("'\""))
        except Exception:
            pass
    return env


ENV_MAP = load_env_file([
    Path.home() / ".ultraedge_mac.env",
    APP_DIR / ".env",
    Path("/root/my-agent/.env"),
    Path("/root/delta-exchange-mcp/.env"),
    Path("/Users/apple/.gemini/antigravity/scratch/delta-exchange-mcp/.env"),
])


def get_cfg(key: str, default: str = "") -> str:
    val = os.environ.get(key) or ENV_MAP.get(key)
    if val:
        return val
    if key == "OPENROUTER_API_KEY":
        kp = Path("/Users/apple/.gemini/antigravity/scratch/ultraedge/.openrouter_key")
        if kp.is_file():
            return kp.read_text().strip()
    return default


PIN_CODE = get_cfg("MY_AGENT_PIN", "__SET_MY_AGENT_PIN_SECRET__")
AUTH_SECRET = get_cfg("MY_AGENT_SECRET", hashlib.sha256((PIN_CODE + "_ultraedge_v6_salt").encode()).hexdigest())
GEMINI_KEY = get_cfg("GEMINI_API_KEY", "")
OPENROUTER_KEY = get_cfg("OPENROUTER_API_KEY", "")
GITHUB_TOKEN = get_cfg("GITHUB_TOKEN", "")
APKS_DIR = (STATIC_DIR / "apks").resolve()

WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
APKS_DIR.mkdir(parents=True, exist_ok=True)
DB_LOCK = threading.Lock()
CONV_CANCEL_LOCK = threading.Lock()
CONV_CANCELS: dict[str, threading.Event] = {}


class _CancelledError(Exception):
    pass


def _register_conv_cancel(conv_id: str) -> threading.Event:
    ev = threading.Event()
    with CONV_CANCEL_LOCK:
        prev = CONV_CANCELS.get(conv_id)
        if prev is not None:
            prev.set()
        CONV_CANCELS[conv_id] = ev
    return ev


def _cancel_conv(conv_id: str) -> None:
    with CONV_CANCEL_LOCK:
        ev = CONV_CANCELS.get(conv_id)
        if ev is not None:
            ev.set()
    threading.Thread(
        target=lambda: _vps_bridge_call("POST", "/bridge/cancel-jobs", {}, timeout=4),
        daemon=True,
    ).start()

try:
    import edge_tts  # type: ignore
except Exception:
    edge_tts = None

try:
    import aiohttp  # type: ignore
except Exception:
    aiohttp = None  # type: ignore

TTS_CACHE: dict[str, tuple[float, bytes]] = {}
TTS_LOCK = threading.Lock()
_TTS_PHRASE_CACHE: dict[tuple[str, str, int], bytes] = {}
_TTS_LOOP: asyncio.AbstractEventLoop | None = None
_TTS_LOOP_INIT = threading.Lock()
_TTS_CONN: Any = None


def _get_tts_loop() -> asyncio.AbstractEventLoop:
    global _TTS_LOOP
    with _TTS_LOOP_INIT:
        if _TTS_LOOP is None or _TTS_LOOP.is_closed():
            lp = asyncio.new_event_loop()
            ev = threading.Event()

            def _runner() -> None:
                asyncio.set_event_loop(lp)
                lp.call_soon(ev.set)
                lp.run_forever()

            threading.Thread(target=_runner, name="TTSWorkerLoop", daemon=True).start()
            ev.wait(timeout=2.0)
            _TTS_LOOP = lp
        return _TTS_LOOP


def store_tts_mp3(mp3: bytes) -> str:
    tid = uuid.uuid4().hex[:12]
    now = time.time()
    with TTS_LOCK:
        for k in [k for k, (ts, _) in TTS_CACHE.items() if now - ts > 120]:
            TTS_CACHE.pop(k, None)
        TTS_CACHE[tid] = (now, mp3)
    return tid


def synthesize_neural_mp3(text: str, lang: str = "hi-IN", profile: int = 0, speed: float = 1.0) -> bytes:
    """Synthesize ultra-fast warm female voice MP3 via edge-tts persistent connector loop (or macOS say fallback)."""
    clean = re.sub(r"[#*_`~|>\[\]]+", " ", text or "")
    clean = re.sub(r"\s+", " ", clean).strip()[:850]
    if not clean:
        return b""

    if edge_tts:
        if lang == "bn-IN":
            voice = "bn-IN-TanishaaNeural"
        elif lang == "as-IN":
            voice = "bn-IN-TanishaaNeural"
            clean = clean.replace("ৰ", "র").replace("ৱ", "ও")
        elif lang == "en-IN":
            voice = "en-IN-NeerjaExpressiveNeural"
        else:
            voice = "hi-IN-SwaraNeural"
        spd = max(0.85, min(1.65, float(speed or 1.0)))
        if profile == 1:
            base_pct, pitch = -2, "+2Hz"
        elif profile == 2:
            base_pct, pitch = 8, "+1Hz"
        else:
            base_pct, pitch = 2, "+0Hz"
        # Do NOT double-speedup server-side when client playbackRate applies speed cleanly
        rate_pct = max(-10, min(20, int(round(base_pct))))
        rate = f"{rate_pct:+d}%"

        if len(clean) <= 120:
            ckey = (clean, voice, rate_pct)
            with TTS_LOCK:
                cached_mp3 = _TTS_PHRASE_CACHE.get(ckey)
            if cached_mp3:
                return cached_mp3

        async def _gen() -> bytes:
            global _TTS_CONN
            if aiohttp and (_TTS_CONN is None or getattr(_TTS_CONN, "closed", True)):
                _TTS_CONN = aiohttp.TCPConnector(limit=8, ttl_dns_cache=300, enable_cleanup_closed=True)
            kw: dict[str, Any] = {"rate": rate, "pitch": pitch}
            if _TTS_CONN is not None:
                kw["connector"] = _TTS_CONN
            comm = edge_tts.Communicate(clean, voice, **kw)
            buf = bytearray()
            async for ch in comm.stream():
                if ch.get("type") == "audio":
                    buf.extend(ch["data"])
            return bytes(buf)

        fut = asyncio.run_coroutine_threadsafe(_gen(), _get_tts_loop())
        mp3 = fut.result(timeout=15)
        if mp3:
            if len(clean) <= 120:
                with TTS_LOCK:
                    if len(_TTS_PHRASE_CACHE) >= 48:
                        _TTS_PHRASE_CACHE.pop(next(iter(_TTS_PHRASE_CACHE)), None)
                    _TTS_PHRASE_CACHE[(clean, voice, rate_pct)] = mp3
            return mp3

    if sys.platform == "darwin":
        mac_voice = "Rishi" if lang == "en-IN" else "Lekha"
        mac_wpm = str(int(max(165, min(280, round(205 * max(0.85, min(1.6, float(speed or 1.0))))))))
        tmp_aiff = Path(f"/tmp/ue_tts_{uuid.uuid4().hex[:8]}.m4a")
        try:
            subprocess.run(["say", "-v", mac_voice, "-r", mac_wpm, "-o", str(tmp_aiff), "--data-format=aac", clean], capture_output=True, timeout=15)
            if tmp_aiff.is_file():
                return tmp_aiff.read_bytes()
        finally:
            try:
                tmp_aiff.unlink()
            except Exception:
                pass
    raise RuntimeError("TTS engine unavailable")


try:
    sys.path.insert(0, str(APP_DIR))
    from github_apk_builder import check_cloud_apk_build, trigger_cloud_apk_build
except Exception:
    trigger_cloud_apk_build = None  # type: ignore
    check_cloud_apk_build = None  # type: ignore

try:
    sys.path.insert(0, str(APP_DIR))
    from live_voice_relay import start_live_voice_server
except Exception:
    start_live_voice_server = None  # type: ignore


# ---------------------------------------------------------------------------
# SQLite Database + Permanent VPS Bridge Cloud Sync (Survives Render Restarts!)
# ---------------------------------------------------------------------------
def _restore_db_from_vps() -> None:
    burl = get_cfg("VPS_BRIDGE_URL", "").rstrip("/")
    bsec = get_cfg("VPS_BRIDGE_SECRET", "").strip()
    if not burl or not bsec or DB_PATH.exists():
        return
    try:
        req = urllib.request.Request(
            f"{burl}/bridge/state/db",
            headers={"Authorization": f"Bearer {bsec}", "User-Agent": "MyAgentSync/5.0"},
        )
        with urllib.request.urlopen(req, timeout=8) as r:
            gz = r.read()
            if gz:
                DB_PATH.write_bytes(gzip.decompress(gz))
                print(f"[DBSync] Restored persistent DB from VPS ({len(gz)}B gz)", flush=True)
    except Exception:
        pass


def sync_db_to_vps_async() -> None:
    burl = get_cfg("VPS_BRIDGE_URL", "").rstrip("/")
    bsec = get_cfg("VPS_BRIDGE_SECRET", "").strip()
    if not burl or not bsec:
        return

    def _job() -> None:
        try:
            with DB_LOCK:
                if not DB_PATH.is_file():
                    return
                raw = DB_PATH.read_bytes()
            gz = gzip.compress(raw, compresslevel=6)
            req = urllib.request.Request(
                f"{burl}/bridge/state/db",
                data=gz,
                headers={
                    "Authorization": f"Bearer {bsec}",
                    "Content-Type": "application/gzip",
                    "User-Agent": "MyAgentSync/5.0",
                },
                method="PUT",
            )
            urllib.request.urlopen(req, timeout=8).read()
        except Exception:
            pass

    threading.Thread(target=_job, daemon=True).start()


def db_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    _restore_db_from_vps()
    with DB_LOCK:
        c = db_conn()
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                model TEXT NOT NULL DEFAULT 'gemini-3.5-flash-lite',
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conv_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                steps_json TEXT DEFAULT '[]',
                thought TEXT DEFAULT '',
                thought_sec REAL DEFAULT 0.0,
                has_image INTEGER DEFAULT 0,
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS artifacts (
                id TEXT PRIMARY KEY,
                conv_id TEXT NOT NULL,
                title TEXT NOT NULL,
                kind TEXT NOT NULL,
                content TEXT NOT NULL,
                preview_url TEXT DEFAULT '',
                request_approval INTEGER DEFAULT 0,
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL DEFAULT 'rule',
                content TEXT NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conv_id, id);
            CREATE INDEX IF NOT EXISTS idx_art_conv ON artifacts(conv_id, created_at);
            """
        )
        cols = {r["name"] for r in c.execute("PRAGMA table_info(messages)").fetchall()}
        if "thought" not in cols:
            c.execute("ALTER TABLE messages ADD COLUMN thought TEXT DEFAULT ''")
        if "thought_sec" not in cols:
            c.execute("ALTER TABLE messages ADD COLUMN thought_sec REAL DEFAULT 0.0")
        c.commit()
        c.close()


def get_all_memories() -> list[dict[str, Any]]:
    with DB_LOCK:
        c = db_conn()
        rows = c.execute("SELECT id, category, content, created_at FROM memories ORDER BY id DESC LIMIT 40").fetchall()
        c.close()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Auth (HMAC-SHA256 Tokens)
# ---------------------------------------------------------------------------
def make_token() -> str:
    exp = int(time.time()) + 30 * 86400
    payload = f"myagent:{exp}"
    sig = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}:{sig}".encode()).decode()


def verify_token(tok: str) -> bool:
    if not tok:
        return False
    try:
        raw = base64.urlsafe_b64decode(tok.encode()).decode()
        parts = raw.split(":")
        if len(parts) != 3 or parts[0] != "myagent":
            return False
        if int(parts[1]) < int(time.time()):
            return False
        expected = hmac.new(AUTH_SECRET.encode(), f"{parts[0]}:{parts[1]}".encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(parts[2], expected)
    except Exception:
        return False


def resolve_path(path_str: str, allow_extra: bool = False) -> Path:
    raw = (path_str or "").strip()
    if raw.startswith("~/"):
        raw = str((Path.home() / raw[2:]).resolve())
    if allow_extra and raw.startswith("/"):
        target = Path(raw).resolve()
        roots = [WORKSPACE_DIR] + ALLOWED_EXTRA_ROOTS
        if os.environ.get("MY_AGENT_MAC_APP") == "1":
            roots.extend([Path.home().resolve(), Path("/Applications").resolve()])
        for root in roots:
            if target == root or root in target.parents:
                return target
        raise ValueError(f"Path outside allowed roots: {raw}")
    cleaned = raw.lstrip("/")
    target = (WORKSPACE_DIR / cleaned).resolve()
    if target != WORKSPACE_DIR and WORKSPACE_DIR not in target.parents:
        raise ValueError("Path escapes workspace directory.")
    return target


def build_diff_summary(old_text: str, new_text: str, path: str) -> dict[str, Any]:
    diff_lines = list(
        difflib.unified_diff(
            old_text.splitlines(),
            new_text.splitlines(),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
            lineterm="",
            n=2,
        )
    )
    added = sum(1 for l in diff_lines if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in diff_lines if l.startswith("-") and not l.startswith("---"))
    return {"added": added, "removed": removed, "diff": "\n".join(diff_lines[:80])}


# ---------------------------------------------------------------------------
# Remote Trading VPS Control Bridge (for Cloud / Render Deployment)
# ---------------------------------------------------------------------------
def _vps_bridge_cfg() -> tuple[str, str]:
    return get_cfg("VPS_BRIDGE_URL", "").rstrip("/"), get_cfg("VPS_BRIDGE_SECRET", "").strip()


def _is_vps_path(raw: str) -> bool:
    s = (raw or "").strip()
    return (
        s.startswith("/root/delta-exchange-mcp")
        or s.startswith("/root/delta-account-2")
        or s.startswith("/root/fyers-trading-mcp")
        or s.startswith("/root/my-agent")
    )


def _is_mac_path(raw: str) -> bool:
    s = (raw or "").strip()
    return s.startswith("/Users/apple") or s.startswith("~/") or s.startswith("/Applications")


def _vps_bridge_call(method: str, path: str, payload: dict[str, Any] | None = None, timeout: int = 32) -> dict[str, Any] | None:
    burl, bsec = _vps_bridge_cfg()
    if not burl or not bsec:
        return None
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        f"{burl}{path}",
        data=data,
        headers={
            "Authorization": f"Bearer {bsec}",
            "Content-Type": "application/json",
            "User-Agent": "MyAgentCloud/4.1",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", errors="ignore"))
    except Exception as exc:
        return {"error": f"VPS bridge error: {exc}"}


def _mac_bridge_call(tool: str, args: dict[str, Any], timeout: int = 120) -> dict[str, Any]:
    res = _vps_bridge_call("POST", "/bridge/mac/exec", {"tool": tool, "args": args, "timeout": timeout}, timeout=timeout + 10)
    if res is None:
        return {"error": "Mac bridge unavailable (VPS_BRIDGE_URL not configured)."}
    return res


# ---------------------------------------------------------------------------
# Real Antigravity Agent Tools
# ---------------------------------------------------------------------------
def tool_list_files(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    sub = str(args.get("path") or "").strip()
    if _is_vps_path(sub):
        res = _vps_bridge_call("POST", "/bridge/file/list", {"path": sub})
        if res is not None:
            return res
    if _is_mac_path(sub) and os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("list_files", args, timeout=25)
    try:
        base = resolve_path(sub, allow_extra=True)
        if not base.exists():
            return {"error": f"Path not found: {sub}"}
        items = []
        for entry in sorted(base.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:120]:
            try:
                rel = str(entry.relative_to(WORKSPACE_DIR))
            except Exception:
                rel = str(entry)
            items.append({
                "path": rel,
                "name": entry.name,
                "type": "dir" if entry.is_dir() else "file",
                "size": entry.stat().st_size if entry.is_file() else 0,
            })
        return {"path": sub or ".", "items": items}
    except Exception as exc:
        return {"error": str(exc)}


def tool_read_file(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    rel = str(args.get("path") or "").strip()
    start_l = max(1, int(args.get("start_line") or 1))
    end_l = int(args.get("end_line") or (start_l + 480))
    if _is_vps_path(rel):
        res = _vps_bridge_call("POST", "/bridge/file/read", {"path": rel, "start_line": start_l, "end_line": end_l})
        if res is not None:
            return res
    if _is_mac_path(rel) and os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("read_file", args, timeout=25)
    try:
        p = resolve_path(rel, allow_extra=True)
        if not p.is_file():
            return {"error": f"File not found: {rel}"}
        if p.name == ".env":
            return {"error": "Reading .env secrets is restricted for security."}
        raw = p.read_text(errors="replace")
        lines = raw.splitlines()
        slice_l = lines[start_l - 1 : min(len(lines), end_l)]
        numbered = "\n".join(f"{i}: {txt}" for i, txt in enumerate(slice_l, start=start_l))
        return {"path": rel, "total_lines": len(lines), "content": numbered[:22000], "raw": raw[:45000]}
    except Exception as exc:
        return {"error": str(exc)}


def tool_write_file(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    rel = str(args.get("path") or "").strip()
    content = str(args.get("content") or "")
    if _is_vps_path(rel):
        res = _vps_bridge_call("POST", "/bridge/file/write", {"path": rel, "content": content})
        if res is not None:
            return res
    if _is_mac_path(rel) and os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("write_file", args, timeout=25)
    try:
        if not rel:
            return {"error": "path is required"}
        p = resolve_path(rel, allow_extra=True)
        if p.name == ".env":
            return {"error": "Modifying .env is restricted."}
        old_text = p.read_text(errors="replace") if p.is_file() else ""
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        diff_info = build_diff_summary(old_text, content, rel)
        out: dict[str, Any] = {
            "ok": True,
            "path": rel,
            "bytes": len(content.encode()),
            "added": diff_info["added"],
            "removed": diff_info["removed"],
            "diff": diff_info["diff"],
        }
        if rel.lower().endswith((".html", ".htm")) and WORKSPACE_DIR in p.parents:
            out["preview_url"] = f"/preview/{urllib.parse.quote(str(p.relative_to(WORKSPACE_DIR)))}"
        return out
    except Exception as exc:
        return {"error": str(exc)}


def tool_edit_file(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    rel = str(args.get("path") or "").strip()
    target = str(args.get("target") or "")
    replacement = str(args.get("replacement") or "")
    if _is_vps_path(rel):
        res = _vps_bridge_call("POST", "/bridge/file/edit", {"path": rel, "target": target, "replacement": replacement})
        if res is not None:
            return res
    if _is_mac_path(rel) and os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("edit_file", args, timeout=25)
    try:
        p = resolve_path(rel, allow_extra=True)
        if not p.is_file():
            return {"error": f"File not found: {rel}"}
        if p.name == ".env":
            return {"error": "Modifying .env is restricted."}
        old_text = p.read_text(errors="replace")
        if target not in old_text:
            return {"error": "Target text not found in file."}
        count = old_text.count(target)
        new_text = old_text.replace(target, replacement)
        p.write_text(new_text)
        diff_info = build_diff_summary(old_text, new_text, rel)
        return {
            "ok": True,
            "path": rel,
            "replacements": count,
            "added": diff_info["added"],
            "removed": diff_info["removed"],
            "diff": diff_info["diff"],
        }
    except Exception as exc:
        return {"error": str(exc)}


def tool_delete_file(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    rel = str(args.get("path") or "").strip()
    try:
        p = resolve_path(rel, allow_extra=False)
        if p == WORKSPACE_DIR:
            return {"error": "Cannot delete workspace root."}
        if p.is_file():
            p.unlink()
            return {"ok": True, "deleted": rel}
        return {"error": f"File not found: {rel}"}
    except Exception as exc:
        return {"error": str(exc)}


def tool_find_files(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Recursively find files by substring/glob across VPS (/root/...), workspace, or Mac folders."""
    pattern = str(args.get("pattern") or args.get("query") or "*").strip()
    sub = str(args.get("path") or "").strip()
    if _is_vps_path(sub):
        cmd = f"find {shlex.quote(sub)} -maxdepth 4 -iname {shlex.quote('*' + pattern.replace('*','') + '*')} 2>/dev/null | head -n 60"
        res = _vps_bridge_call("POST", "/bridge/cmd", {"command": cmd, "timeout": 12})
        if res is not None:
            files = [ln.strip() for ln in (res.get("stdout") or "").splitlines() if ln.strip()]
            return {"path": sub, "pattern": pattern, "files": files}
    if _is_mac_path(sub) and os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("find_files", args, timeout=25)
    try:
        base = resolve_path(sub, allow_extra=True)
        q = pattern.replace("*", "").lower()
        found = []
        for p in base.rglob("*"):
            if p.name == ".env" or "/.git/" in str(p):
                continue
            if not q or q in p.name.lower() or q in str(p).lower():
                found.append(str(p))
                if len(found) >= 60:
                    break
        return {"path": str(base), "pattern": pattern, "files": found}
    except Exception as exc:
        return {"error": str(exc)}


def tool_grep_search(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    pattern = str(args.get("pattern") or "").strip()
    sub = str(args.get("path") or "").strip()
    if not pattern:
        return {"error": "pattern is required"}
    if _is_vps_path(sub):
        res = _vps_bridge_call("POST", "/bridge/file/grep", {"pattern": pattern, "path": sub})
        if res is not None:
            return res
    if _is_mac_path(sub) and os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("grep_search", args, timeout=25)
    try:
        base = resolve_path(sub, allow_extra=True)
        matches = []
        files = [base] if base.is_file() else [f for f in base.rglob("*") if f.is_file() and f.name != ".env" and f.stat().st_size < 500_000]
        rx = re.compile(pattern, re.IGNORECASE)
        for f in files[:200]:
            try:
                for idx, line in enumerate(f.read_text(errors="ignore").splitlines(), start=1):
                    if rx.search(line):
                        matches.append({"file": str(f), "line": idx, "text": line[:160]})
                        if len(matches) >= 40:
                            return {"pattern": pattern, "matches": matches, "truncated": True}
            except Exception:
                pass
        return {"pattern": pattern, "matches": matches}
    except Exception as exc:
        return {"error": str(exc)}


def tool_run_python(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    code = str(args.get("code") or "")
    cwd = str(args.get("cwd") or "/root/delta-exchange-mcp").strip()
    env_tgt = str(args.get("env") or "auto").strip().lower()
    t_sec = min(180, max(10, int(args.get("timeout") or 90)))
    if not code.strip():
        return {"error": "code is required"}
    if env_tgt != "local":
        res = _vps_bridge_call("POST", "/bridge/python", {"code": code, "cwd": cwd, "timeout": t_sec}, timeout=t_sec + 12)
        if res is not None:
            return res
    elif os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("run_python", args, timeout=t_sec + 10)
    try:
        local_cwd = cwd if (os.environ.get("MY_AGENT_MAC_APP") == "1" and Path(cwd).is_dir()) else str(WORKSPACE_DIR)
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=local_cwd,
            capture_output=True,
            text=True,
            timeout=t_sec,
        )
        return {"exit_code": proc.returncode, "cwd": local_cwd, "stdout": (proc.stdout or "")[:14000], "stderr": (proc.stderr or "")[:4000]}
    except subprocess.TimeoutExpired:
        return {"error": f"Python execution timed out ({t_sec}s limit)."}
    except Exception as exc:
        return {"error": str(exc)}


def tool_run_command(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    cmd = str(args.get("command") or "").strip()
    cwd = str(args.get("cwd") or "/root/delta-exchange-mcp").strip()
    target = str(args.get("target") or "vps").strip().lower()
    t_sec = min(180, max(10, int(args.get("timeout") or 90)))
    if not cmd:
        return {"error": "command is required"}
    for pat in DANGEROUS_SHELL_PATTERNS:
        if re.search(pat, cmd, re.IGNORECASE):
            return {"error": "Blocked destructive OS command for safety."}
    if target != "mac":
        res = _vps_bridge_call("POST", "/bridge/cmd", {"command": cmd, "cwd": cwd, "timeout": t_sec}, timeout=t_sec + 12)
        if res is not None:
            return res
    elif os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("run_command", args, timeout=t_sec + 10)
    try:
        local_cwd = cwd if (os.environ.get("MY_AGENT_MAC_APP") == "1" and Path(cwd).is_dir()) else str(WORKSPACE_DIR)
        proc = subprocess.run(
            cmd,
            shell=True,
            cwd=local_cwd,
            capture_output=True,
            text=True,
            timeout=t_sec,
        )
        return {"exit_code": proc.returncode, "cwd": local_cwd, "stdout": (proc.stdout or "")[:14000], "stderr": (proc.stderr or "")[:4000]}
    except subprocess.TimeoutExpired:
        return {"error": f"Command timed out ({t_sec}s limit)."}
    except Exception as exc:
        return {"error": str(exc)}


_WEB_CACHE_LOCK = threading.Lock()
_WEB_SEARCH_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_URL_FETCH_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_WEB_UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36"


def _http_read_text(req: urllib.request.Request, timeout: float = 4.5, max_bytes: int = 240000) -> str:
    req.add_header("Accept-Encoding", "gzip")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(max_bytes)
        enc = (r.headers.get("Content-Encoding") or "").lower()
    if "gzip" in enc or raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    return raw.decode("utf-8", errors="ignore")


def _search_bing_rss(query: str) -> list[dict[str, str]]:
    req = urllib.request.Request(
        f"https://www.bing.com/search?format=rss&q={urllib.parse.quote(query)}",
        headers={"User-Agent": _WEB_UA},
    )
    root = ET.fromstring(_http_read_text(req, timeout=4.0))
    out: list[dict[str, str]] = []
    for item in root.findall(".//item")[:8]:
        t = html.unescape((item.findtext("title") or "").strip())
        u = (item.findtext("link") or "").strip()
        d = html.unescape(re.sub(r"<[^>]+>", "", (item.findtext("description") or "").strip()))
        if t and u:
            out.append({"title": t[:140], "url": u[:260], "snippet": re.sub(r"\s+", " ", d)[:280], "source": "bing"})
    return out


def _search_bing_news_rss(query: str) -> list[dict[str, str]]:
    req = urllib.request.Request(
        f"https://www.bing.com/news/search?q={urllib.parse.quote(query)}&format=rss",
        headers={"User-Agent": _WEB_UA},
    )
    body = _http_read_text(req, timeout=4.0)
    out: list[dict[str, str]] = []
    for it in re.findall(r"<item>([\s\S]*?)</item>", body)[:6]:
        tm = re.search(r"<title>([\s\S]*?)</title>", it)
        lm = re.search(r"<link>([\s\S]*?)</link>", it)
        dm = re.search(r"<description>([\s\S]*?)</description>", it)
        pm = re.search(r"<pubDate>([\s\S]*?)</pubDate>", it)
        t = html.unescape(re.sub(r"<[^>]+>", "", tm.group(1) if tm else "")).strip()
        u = html.unescape((lm.group(1) if lm else "").strip())
        d = html.unescape(re.sub(r"<[^>]+>", "", dm.group(1) if dm else "")).strip()
        pub = (pm.group(1) if pm else "").strip()
        if "url=" in u:
            um = re.search(r"url=([^&]+)", u)
            if um:
                u = urllib.parse.unquote(um.group(1))
        if t and u:
            snip = f"{d[:230]} ({pub[:16]})".strip() if pub else d[:260]
            out.append({"title": t[:140], "url": u[:260], "snippet": re.sub(r"\s+", " ", snip), "source": "bing_news"})
    return out


def _search_gnews_rss(query: str) -> list[dict[str, str]]:
    req = urllib.request.Request(
        f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en",
        headers={"User-Agent": _WEB_UA},
    )
    root = ET.fromstring(_http_read_text(req, timeout=4.2))
    out: list[dict[str, str]] = []
    for item in root.findall(".//item")[:6]:
        t = html.unescape((item.findtext("title") or "").strip())
        u = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if t and u:
            out.append({"title": t[:140], "url": u[:260], "snippet": pub[:120], "source": "gnews"})
    return out


def _search_ddg_instant(query: str) -> str:
    req = urllib.request.Request(
        f"https://api.duckduckgo.com/?{urllib.parse.urlencode({'q': query, 'format': 'json', 'no_html': '1', 'skip_disambig': '1'})}",
        headers={"User-Agent": _WEB_UA},
    )
    d = json.loads(_http_read_text(req, timeout=3.0) or "{}")
    ans = str(d.get("Answer") or d.get("AbstractText") or "").strip()
    return ans[:600]


def tool_web_search(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    query = str(args.get("query") or "").strip()
    if not query:
        return {"error": "query is required"}

    norm_q = re.sub(r"\s+", " ", query.lower()).strip()
    now_t = time.time()
    with _WEB_CACHE_LOCK:
        cached = _WEB_SEARCH_CACHE.get(norm_q)
        if cached and (now_t - cached[0]) < 90.0:
            res_copy = dict(cached[1])
            res_copy["cached"] = True
            res_copy["elapsed_ms"] = 1
            return res_copy

    t0 = time.time()
    by_src: dict[str, list[dict[str, str]]] = {}
    instant = ""
    sources_used: list[str] = []

    ex = ThreadPoolExecutor(max_workers=4)
    try:
        fut_map = {
            ex.submit(_search_bing_news_rss, query): "bing_news",
            ex.submit(_search_bing_rss, query): "bing",
            ex.submit(_search_gnews_rss, query): "gnews",
            ex.submit(_search_ddg_instant, query): "instant",
        }
        pending = set(fut_map.keys())
        first_rich_ts: float | None = None
        deadline = t0 + 2.8
        while pending:
            now_chk = time.time()
            has_news = bool(by_src.get("bing_news") or by_src.get("gnews"))
            has_web = bool(by_src.get("bing"))
            if has_news and has_web:
                break
            if first_rich_ts is not None:
                rem = min(deadline - now_chk, (first_rich_ts + 0.55) - now_chk)
            else:
                rem = deadline - now_chk
            if rem <= 0:
                break
            done, pending = wait(pending, timeout=rem, return_when=FIRST_COMPLETED)
            if not done:
                break
            for fut in done:
                src = fut_map[fut]
                try:
                    val = fut.result()
                    if src == "instant" and isinstance(val, str) and val:
                        instant = val
                        sources_used.append("instant")
                    elif isinstance(val, list) and val:
                        sources_used.append(src)
                        by_src[src] = val
                        if first_rich_ts is None:
                            first_rich_ts = time.time()
                except Exception:
                    pass
    except Exception:
        pass
    finally:
        ex.shutdown(wait=False)

    # Round-robin interleave news snippets + general web results for high precision & zero boilerplate bloat
    merged: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    order = ["bing_news", "gnews", "bing"]
    for idx in range(6):
        for s_name in order:
            rows = by_src.get(s_name) or []
            if idx < len(rows):
                item = rows[idx]
                u_key = item.get("url", "").split("#")[0].rstrip("/").lower()
                if u_key and u_key not in seen_urls:
                    seen_urls.add(u_key)
                    merged.append(item)
                if len(merged) >= 8:
                    break
        if len(merged) >= 8:
            break

    if not merged and not instant:
        return {"error": "Web search returned no live results (network timeout)"}

    payload: dict[str, Any] = {
        "query": query,
        "elapsed_ms": int((time.time() - t0) * 1000),
        "sources": sources_used,
        "results": merged[:8],
    }
    if instant:
        payload["instant_answer"] = instant
    with _WEB_CACHE_LOCK:
        if len(_WEB_SEARCH_CACHE) >= 64:
            _WEB_SEARCH_CACHE.pop(next(iter(_WEB_SEARCH_CACHE)), None)
        _WEB_SEARCH_CACHE[norm_q] = (time.time(), payload)
    return payload


def _fetch_single_url(url: str) -> dict[str, Any]:
    u = str(url or "").strip()
    if not u.startswith(("http://", "https://")):
        return {"url": u, "error": "URL must start with http:// or https://"}
    now_t = time.time()
    with _WEB_CACHE_LOCK:
        cached = _URL_FETCH_CACHE.get(u)
        if cached and (now_t - cached[0]) < 60.0:
            res = dict(cached[1])
            res["cached"] = True
            return res
    try:
        req = urllib.request.Request(u, headers={"User-Agent": _WEB_UA})
        raw = _http_read_text(req, timeout=5.5, max_bytes=160000)
        main_m = re.search(r"<(article|main)[^>]*>([\s\S]{300,}?)</\1>", raw, re.I)
        chunk = main_m.group(2) if main_m else raw
        text = re.sub(r"<(script|style|noscript|svg|nav|footer)[^>]*>.*?</\1>", " ", chunk, flags=re.S | re.I)
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        text = re.sub(r"\s+", " ", text).strip()
        out = {"url": u, "text": text[:6500]}
        with _WEB_CACHE_LOCK:
            if len(_URL_FETCH_CACHE) >= 48:
                _URL_FETCH_CACHE.pop(next(iter(_URL_FETCH_CACHE)), None)
            _URL_FETCH_CACHE[u] = (time.time(), out)
        return out
    except Exception as exc:
        return {"url": u, "error": str(exc)}


def tool_fetch_url(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    urls_raw = args.get("urls")
    if isinstance(urls_raw, list) and urls_raw:
        clean_urls = [str(x).strip() for x in urls_raw[:3] if str(x).strip()]
        if len(clean_urls) == 1:
            return _fetch_single_url(clean_urls[0])
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=min(3, len(clean_urls))) as ex:
            pages = list(ex.map(_fetch_single_url, clean_urls))
        return {"elapsed_ms": int((time.time() - t0) * 1000), "pages": pages}
    url = str(args.get("url") or "").strip()
    if not url:
        return {"error": "url or urls is required"}
    return _fetch_single_url(url)


def tool_update_plan(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    title = str(args.get("title") or "Task Plan")[:80]
    steps_raw = args.get("steps") or []
    clean_steps = []
    if isinstance(steps_raw, list):
        for s in steps_raw[:12]:
            if isinstance(s, dict):
                clean_steps.append({"text": str(s.get("text") or "")[:120], "status": str(s.get("status") or "todo")})
            else:
                clean_steps.append({"text": str(s)[:120], "status": "todo"})
    return {"ok": True, "plan_title": title, "steps": clean_steps}


def tool_create_artifact(args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    title = str(args.get("title") or "Artifact")[:90]
    kind = str(args.get("kind") or "report").lower()
    if kind not in ("plan", "report", "app"):
        kind = "report"
    content = str(args.get("content") or "")
    req_appr = 1 if args.get("request_approval") else 0
    art_id = uuid.uuid4().hex[:10]
    conv_id = str(ctx.get("conv_id") or "")
    preview_url = ""

    if kind == "app":
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", title.lower()).strip("_") or "app"
        rel = f"artifacts/{slug}_{art_id[:4]}.html"
        fp = resolve_path(rel, allow_extra=False)
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content)
        preview_url = f"/preview/{urllib.parse.quote(rel)}"

    with DB_LOCK:
        c = db_conn()
        c.execute(
            "INSERT INTO artifacts (id, conv_id, title, kind, content, preview_url, request_approval, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (art_id, conv_id, title, kind, content, preview_url, req_appr, int(time.time())),
        )
        c.commit()
        c.close()

    return {"ok": True, "artifact_id": art_id, "title": title, "kind": kind, "preview_url": preview_url, "request_approval": bool(req_appr)}


def _delta_signed_get(api_key: str, api_secret: str, path: str) -> dict[str, Any]:
    ts = str(int(time.time()))
    sig_payload = f"GET{ts}{path}"
    sig = hmac.new(api_secret.encode(), sig_payload.encode(), hashlib.sha256).hexdigest()
    req = urllib.request.Request(
        f"https://api.india.delta.exchange{path}",
        headers={
            "api-key": api_key,
            "timestamp": ts,
            "signature": sig,
            "User-Agent": "MyAgent/4.1",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode("utf-8", errors="ignore"))


def tool_delta_live_overview(_args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Ultra-fast live overview of Delta 1, Delta 2, Fyers Options & Auto-Healers via VPS Bridge."""
    res = _vps_bridge_call("GET", "/bridge/full-overview", timeout=12)
    if res is not None and "error" not in res:
        return res
    res2 = _vps_bridge_call("GET", "/bridge/delta-overview", timeout=10)
    if res2 is not None and "error" not in res2:
        return res2
    now_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")
    svcs = ("delta-smc-bot.service", "delta-bot-acc2.service", "delta-guardian.service")
    out: dict[str, Any] = {"time_ist": now_ist, "services": {}, "accounts": {}, "live_prices": {}}

    # Cloud / Hugging Face Spaces mode: if local VPS bot state files are absent, query Delta Exchange India API directly!
    local_d1 = Path("/root/delta-exchange-mcp/ai_live_state.json")
    local_d2 = Path("/root/delta-account-2/ai_swing_state_acc2.json")
    try:
        has_local = local_d1.exists() or local_d2.exists()
    except Exception:
        has_local = False
    if not has_local:
        out["mode"] = "cloud_direct_delta_api"
        usd_inr = 85.0
        for label, k_env, s_env in (
            ("delta_1", "DELTA1_API_KEY", "DELTA1_API_SECRET"),
            ("delta_2", "DELTA2_API_KEY", "DELTA2_API_SECRET"),
        ):
            ak, asec = get_cfg(k_env), get_cfg(s_env)
            if not ak or not asec:
                out["accounts"][label] = {"note": f"{k_env} not set in cloud secrets"}
                continue
            acc: dict[str, Any] = {"open_positions": []}
            try:
                wb = _delta_signed_get(ak, asec, "/v2/wallet/balances").get("result") or []
                for row in wb:
                    if str(row.get("asset_symbol") or "").upper() == "USD":
                        bal = float(row.get("balance") or 0)
                        avail = float(row.get("available_balance") or 0)
                        acc["wallet_usd"] = round(bal, 2)
                        acc["wallet_inr"] = round(bal * usd_inr, 0)
                        acc["available_usd"] = round(avail, 2)
            except Exception as exc:
                acc["wallet_error"] = str(exc)[:100]
            try:
                pos = _delta_signed_get(ak, asec, "/v2/positions/margined").get("result") or []
                for p in pos:
                    sz = float(p.get("size") or 0)
                    if sz == 0:
                        continue
                    sym = str(p.get("product_symbol") or "")
                    upnl_usd = float(p.get("unrealized_pnl") or 0)
                    acc["open_positions"].append({
                        "symbol": sym,
                        "side": "buy" if sz > 0 else "sell",
                        "qty": abs(sz),
                        "entry": float(p.get("entry_price") or 0),
                        "mark": float(p.get("mark_price") or 0),
                        "unrealized_pnl_usd": round(upnl_usd, 2),
                        "unrealized_pnl_inr": round(upnl_usd * usd_inr, 0),
                    })
                    if p.get("mark_price"):
                        out["live_prices"][sym] = float(p["mark_price"])
            except Exception as exc:
                acc["positions_error"] = str(exc)[:100]
            out["accounts"][label] = acc
        return out

    # 1 single systemctl call instead of 3 sequential calls
    try:
        p = subprocess.run(["systemctl", "is-active", *svcs], capture_output=True, text=True, timeout=3)
        states = (p.stdout or "").splitlines()
        for idx, svc in enumerate(svcs):
            out["services"][svc] = states[idx].strip() if idx < len(states) else "unknown"
    except Exception:
        for svc in svcs:
            out["services"][svc] = "unknown"

    today = datetime.now(IST).strftime("%Y-%m-%d")
    today_str = datetime.now(IST).strftime("%d %b")
    open_syms: set[str] = set()
    raw_states: dict[str, dict[str, Any]] = {}
    for label, spath in (
        ("delta_1", local_d1),
        ("delta_2", local_d2),
    ):
        if spath.exists():
            try:
                st = json.loads(spath.read_text())
                raw_states[label] = st
                open_syms.update((st.get("bot_positions") or {}).keys())
            except Exception:
                pass

    # Only fetch tiny individual tickers for open positions (fast ~0.1s vs 500KB full /v2/tickers!)
    for sym in list(open_syms)[:6]:
        try:
            req = urllib.request.Request(f"https://api.india.delta.exchange/v2/tickers/{sym}", headers={"User-Agent": "Mozilla/5.0"})
            tk = json.loads(urllib.request.urlopen(req, timeout=3).read()).get("result") or {}
            out["live_prices"][sym] = float(tk.get("mark_price") or tk.get("close") or 0)
        except Exception:
            pass

    for label, svc in (("delta_1", "delta-smc-bot.service"), ("delta_2", "delta-bot-acc2.service")):
        st = raw_states.get(label) or {}
        db = (st.get("day_stats") or {}).get(today, {"sl_morning": 0, "sl_evening": 0, "trades": 0})
        open_p = []
        for sym, r in (st.get("bot_positions") or {}).items():
            cur = out["live_prices"].get(sym, float(r.get("entry") or 0))
            ent = float(r.get("entry") or 0)
            rsk = max(1e-9, float(r.get("risk") or 1))
            unrl_r = ((cur - ent) / rsk) if r.get("side") == "buy" else ((ent - cur) / rsk)
            open_p.append({
                "symbol": sym, "side": r.get("side"), "qty": r.get("size"),
                "entry": ent, "now": cur, "sl": r.get("sl"), "tp": r.get("tp"),
                "unrl_r": round(unrl_r, 2), "mfe_r": r.get("mfe", 0),
            })
        closed = st.get("closed_journal") or []
        today_closed = [x for x in closed if today_str in str(x.get("exit_dt") or "")]
        today_pnl_inr = sum(float(x.get("pnl_inr") or 0) for x in today_closed)
        acc: dict[str, Any] = {
            "today_stats": db,
            "today_closed_count": len(today_closed),
            "today_closed_pnl_inr": round(today_pnl_inr, 0),
            "open_positions": open_p,
            "recent_closed": [
                {"symbol": x.get("symbol"), "side": x.get("side"), "outcome": x.get("outcome"), "gross_r": x.get("gross_r"), "pnl_inr": x.get("pnl_inr"), "exit_dt": x.get("exit_dt")}
                for x in closed[-5:]
            ],
        }
        try:
            lg = subprocess.run(["journalctl", "-u", svc, "-n", "4", "--no-pager"], capture_output=True, text=True, timeout=2)
            acc["recent_logs"] = [l.split("]: ", 1)[-1][:160] for l in (lg.stdout or "").splitlines()[-3:]]
        except Exception:
            pass
        out["accounts"][label] = acc
    return out


def tool_build_android_apk(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    if not trigger_cloud_apk_build:
        return {"error": "GitHub APK builder module not loaded."}
    tok = os.environ.get("GITHUB_TOKEN") or GITHUB_TOKEN or load_env_file([APP_DIR / ".env", Path("/root/my-agent/.env")]).get("GITHUB_TOKEN", "")
    app_name = str(args.get("app_name") or "MyCustomApp").strip()[:40]
    pkg = str(args.get("package_id") or "").strip()
    url_ov = str(args.get("url_override") or "").strip()
    bg = str(args.get("bg_hex") or "#131418").strip()
    html_src = str(args.get("html_content") or "")
    html_path = str(args.get("html_file_path") or "").strip()
    if not html_src and html_path:
        try:
            p = resolve_path(html_path, allow_extra=False)
            if p.is_file():
                html_src = p.read_text(errors="replace")
        except Exception as exc:
            return {"error": f"Could not read html_file_path: {exc}"}
    try:
        return trigger_cloud_apk_build(tok, app_name, html_src, package_id=pkg, url_override=url_ov, bg_hex=bg)
    except Exception as exc:
        return {"error": str(exc)}


def tool_check_apk_build(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    if not check_cloud_apk_build:
        return {"error": "GitHub APK builder module not loaded."}
    tok = os.environ.get("GITHUB_TOKEN") or GITHUB_TOKEN or load_env_file([APP_DIR / ".env", Path("/root/my-agent/.env")]).get("GITHUB_TOKEN", "")
    tag = str(args.get("tag") or "").strip()
    if not tag:
        return {"error": "tag is required"}
    try:
        return check_cloud_apk_build(tok, tag, APKS_DIR)
    except Exception as exc:
        return {"error": str(exc)}


def tool_generate_image(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Generate a real AI image (logo, UI icon, poster, art) and save into workspace/images/."""
    prompt = str(args.get("prompt") or "").strip()
    if not prompt:
        return {"error": "prompt is required"}
    raw_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(args.get("filename") or "image")).strip("_")[:36] or "image"
    fname = f"{raw_name}_{uuid.uuid4().hex[:6]}.jpg"
    width = max(256, min(1024, int(args.get("width") or 768)))
    height = max(256, min(1024, int(args.get("height") or 768)))
    img_dir = (WORKSPACE_DIR / "images").resolve()
    img_dir.mkdir(parents=True, exist_ok=True)
    out_path = img_dir / fname
    try:
        q = urllib.parse.quote(prompt[:420])
        seed = int(time.time() * 1000) % 999999
        url = f"https://image.pollinations.ai/prompt/{q}?width={width}&height={height}&seed={seed}&nologo=true"
        req = urllib.request.Request(url, headers={"User-Agent": "MyAgent/5.0"})
        with urllib.request.urlopen(req, timeout=28) as r:
            raw = r.read()
        if not raw or len(raw) < 1000:
            return {"error": "Image generation returned empty output."}
        out_path.write_bytes(raw)
        rel = f"images/{fname}"
        return {
            "ok": True,
            "path": rel,
            "preview_url": f"/preview/{urllib.parse.quote(rel)}",
            "bytes": len(raw),
            "prompt": prompt[:200],
        }
    except Exception as exc:
        return {"error": f"Image generation failed: {exc}"}


def tool_save_memory(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Permanently remember a user rule, preference, or setup note (/learn)."""
    content = str(args.get("rule") or args.get("content") or "").strip()
    cat = str(args.get("category") or "rule").strip()[:30]
    if not content:
        return {"error": "rule/content is required"}
    now_ts = int(time.time())
    with DB_LOCK:
        c = db_conn()
        cur = c.execute("INSERT INTO memories (category, content, created_at) VALUES (?, ?, ?)", (cat, content[:600], now_ts))
        mid = cur.lastrowid
        c.commit()
        c.close()
    sync_db_to_vps_async()
    return {"ok": True, "id": mid, "category": cat, "content": content[:600]}


def tool_list_memories(_args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    return {"memories": get_all_memories()}


def tool_ask_question(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Present clickable multiple-choice options directly inside chat (exact Antigravity UX)."""
    q = str(args.get("question") or "").strip()
    opts = [str(x).strip() for x in (args.get("options") or []) if str(x).strip()][:6]
    if not q or not opts:
        return {"error": "question and options are required"}
    return {"ok": True, "question": q, "options": opts, "interactive_choice": True}


def tool_schedule_task(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """List, create, or delete 24/7 Cloud VPS cron automations (/schedule)."""
    action = str(args.get("action") or "list").strip().lower()
    if action == "list":
        res = _vps_bridge_call("GET", "/bridge/cron/list", timeout=8)
        return res if res is not None else {"error": "VPS bridge not connected."}
    if action == "add":
        res = _vps_bridge_call(
            "POST",
            "/bridge/cron/add",
            {"name": args.get("name") or "task", "cron": args.get("cron") or "", "command": args.get("command") or ""},
            timeout=8,
        )
        return res if res is not None else {"error": "VPS bridge not connected."}
    if action == "delete":
        res = _vps_bridge_call("POST", "/bridge/cron/delete", {"name": args.get("name") or ""}, timeout=8)
        return res if res is not None else {"error": "VPS bridge not connected."}
    return {"error": "action must be list, add, or delete"}


SELF_REPO = "saidul1992/ultraedge-server"


def tool_browse_web(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Lightweight JS-rendered web page reader & scraper (Jina Reader + HTML fallback) for 512MB cloud servers."""
    url = str(args.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        return {"error": "Valid http/https URL is required"}
    try:
        jurl = f"https://r.jina.ai/{url}"
        req = urllib.request.Request(jurl, headers={"User-Agent": "UltraEdge/6.0", "Accept": "text/plain"})
        with urllib.request.urlopen(req, timeout=18) as r:
            txt = r.read().decode("utf-8", errors="ignore").strip()
        if txt and len(txt) > 80:
            return {"ok": True, "url": url, "engine": "jina_js_reader", "content": txt[:9000]}
    except Exception:
        pass
    return tool_fetch_url({"url": url}, _ctx)
SELF_ALLOWED_PATHS = {
    "server/agent_server.py",
    "server/live_voice_relay.py",
    "server/cloud_gateway.py",
    "server/github_apk_builder.py",
    "server/static/index.html",
    "Dockerfile",
    "requirements.txt",
}


def tool_self_read_my_agent(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Read My Agent's own source code file (from local container) with line numbers before self-upgrading."""
    rel = str(args.get("path") or "").strip().lstrip("/")
    if rel not in SELF_ALLOWED_PATHS:
        return {"error": f"Allowed self files: {sorted(SELF_ALLOWED_PATHS)}"}
    local_p = (APP_DIR.parent / rel).resolve()
    if not local_p.is_file():
        local_p = (APP_DIR / rel.replace("server/", "", 1)).resolve()
    if not local_p.is_file():
        return {"error": f"Self file not found: {rel}"}
    raw = local_p.read_text(errors="replace")
    lines = raw.splitlines()
    s_l = max(1, int(args.get("start_line") or 1))
    e_l = int(args.get("end_line") or (s_l + 220))
    sl = lines[s_l - 1 : min(len(lines), e_l)]
    numbered = "\n".join(f"{i}: {t}" for i, t in enumerate(sl, start=s_l))
    return {"path": rel, "total_lines": len(lines), "content": numbered[:9000]}


def tool_self_update_my_agent(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """
    Safely self-edit & auto-deploy My Agent's own code on GitHub -> Render (~15s zero-touch redeploy).
    Supports exact find-and-replace (`target` + `replacement`) with mandatory Python syntax guard (`py_compile`)
    and automatic secret-leak scanner so My Agent can NEVER brick itself or leak keys!
    """
    rel = str(args.get("path") or "").strip().lstrip("/")
    target = str(args.get("target") or "")
    replacement = str(args.get("replacement") or "")
    commit_msg = str(args.get("commit_message") or f"Self-upgrade {rel}").strip()[:120]
    if rel not in SELF_ALLOWED_PATHS:
        return {"error": f"Allowed self files: {sorted(SELF_ALLOWED_PATHS)}"}
    if not target:
        return {"error": "target text is required for safe self-edit"}
    tok = os.environ.get("GITHUB_TOKEN") or GITHUB_TOKEN
    if not tok:
        return {"error": "GITHUB_TOKEN missing in cloud env."}

    gh_hdrs = {
        "Authorization": f"Bearer {tok}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "MyAgentSelfUpgrade/5.3",
    }
    try:
        # 1) Fetch current file + SHA from GitHub
        url = f"https://api.github.com/repos/{SELF_REPO}/contents/{rel}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=gh_hdrs), timeout=15) as r:
            meta = json.loads(r.read().decode("utf-8"))
        sha = meta["sha"]
        old_text = base64.b64decode(meta["content"]).decode("utf-8")
        if target not in old_text:
            return {"error": "Target text not found in current GitHub file. Call self_read_my_agent first."}
        new_text = old_text.replace(target, replacement, 1)

        # 2) Secret leak guard
        for bad in ("AIzaSy", "ghp_", "rnd_", "hf_"):
            if bad in new_text:
                return {"error": f"Blocked: potential secret token ({bad}) detected in self-edit!"}

        # 3) Mandatory Python syntax check before pushing (prevents self-bricking!)
        if rel.endswith(".py"):
            try:
                compile(new_text, rel, "exec")
            except SyntaxError as se:
                return {"error": f"Python syntax error blocked push: {se}"}

        # 4) Commit & push to GitHub (triggers Render automatic redeploy in ~15-20s!)
        put_body = {
            "message": commit_msg,
            "content": base64.b64encode(new_text.encode("utf-8")).decode("ascii"),
            "sha": sha,
            "branch": "main",
        }
        with urllib.request.urlopen(
            urllib.request.Request(url, data=json.dumps(put_body).encode("utf-8"), headers=gh_hdrs, method="PUT"),
            timeout=20,
        ) as r:
            res = json.loads(r.read().decode("utf-8"))
        # 5) Trigger Render deploy explicitly if RENDER_API_KEY / local token exists (never rely only on webhook!)
        render_deploy_id = ""
        rtok = get_cfg("RENDER_API_KEY", "").strip()
        if not rtok:
            rtok_p = Path("/Users/apple/.gemini/antigravity/scratch/my-agent/.render_token")
            if rtok_p.is_file():
                rtok = rtok_p.read_text(errors="ignore").strip()
        if rtok:
            try:
                dreq = urllib.request.Request(
                    "https://api.render.com/v1/services/srv-dcbh5kbl550s73ck6ihg/deploys",
                    data=b'{"clearCache":"do_not_clear"}',
                    headers={"Authorization": f"Bearer {rtok}", "Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(dreq, timeout=10) as dr:
                    render_deploy_id = str(json.loads(dr.read().decode()).get("id") or "")
            except Exception:
                pass
        elif os.environ.get("MY_AGENT_MAC_APP") != "1":
            try:
                mres = _mac_bridge_call("trigger_render_deploy", {}, timeout=18)
                render_deploy_id = str(mres.get("render_deploy_id") or "")
            except Exception:
                pass
        diff_info = build_diff_summary(old_text, new_text, rel)
        return {
            "ok": True,
            "path": rel,
            "commit": (res.get("commit") or {}).get("sha", "")[:8],
            "render_deploy_id": render_deploy_id or None,
            "auto_deploy": f"Render deploy {'triggered (' + render_deploy_id + ')' if render_deploy_id else 'queued via GitHub push'} — live in ~45s!",
            "added": diff_info["added"],
            "removed": diff_info["removed"],
            "diff": diff_info["diff"],
        }
    except Exception as exc:
        return {"error": f"Self-upgrade failed: {exc}"}


def _find_adb_binary() -> str | None:
    cand = [
        os.environ.get("MY_AGENT_LOCAL_ADB", "").strip(),
        "/Users/apple/.gemini/antigravity/scratch/android-tools/platform-tools/adb",
        shutil.which("adb") or "",
    ]
    for c in cand:
        if c and Path(c).is_file():
            return c
    return None


def tool_android_adb(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Inspect & fix USB-connected Android phones (vibration, ringtone, DND, dumpsys, APK install) via ADB."""
    action = str(args.get("action") or "diagnostics").strip().lower()
    command = str(args.get("command") or "").strip()
    apk_path = str(args.get("apk_path") or "").strip()
    adb = _find_adb_binary()
    if not adb and os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("android_adb", args, timeout=45)
    if not adb:
        return {
            "usb_adb_available_here": False,
            "note": (
                "USB ADB is only directly accessible when running inside UltraEdge AI Mac Desktop App (where the phone USB cable is plugged in). "
                "On Cloud Web/Mobile, open 'UltraEdge AI.app' on Mac to run live USB fixes, OR run these adb steps on Mac:"
            ),
            "suggested_adb_commands": [
                "/Users/apple/.gemini/antigravity/scratch/android-tools/platform-tools/adb devices -l",
                "/Users/apple/.gemini/antigravity/scratch/android-tools/platform-tools/adb shell settings put system vibrate_when_ringing 1",
                "/Users/apple/.gemini/antigravity/scratch/android-tools/platform-tools/adb shell settings put global zen_mode 0",
            ],
        }

    def _run_adb(argv: list[str], timeout: int = 20) -> dict[str, Any]:
        p = subprocess.run([adb, *argv], capture_output=True, text=True, timeout=timeout)
        return {"returncode": p.returncode, "stdout": (p.stdout or "")[:8000], "stderr": (p.stderr or "")[:3000]}

    try:
        devs = _run_adb(["devices", "-l"])
        if action == "devices":
            return {"ok": True, "adb": adb, **devs}
        lines = [l for l in (devs.get("stdout") or "").splitlines()[1:] if "\tdevice" in l]
        if not lines:
            return {
                "ok": False,
                "error": "Koi Android phone USB Debugging se connected nahi dikh raha hai. Cable lagakar phone par 'Allow USB debugging' tap karein.",
                "raw_devices": devs.get("stdout", ""),
            }
        if action == "diagnostics":
            script = (
                "echo '=== DEVICE ==='; getprop ro.product.model; getprop ro.build.display.id; getprop ro.build.version.release; "
                "echo '=== AUDIO_RINGTONE_VIBRATE ==='; "
                "settings get system vibrate_when_ringing; settings get system haptic_feedback_enabled; settings get global zen_mode; "
                "settings get system ringtone; settings get system notification_sound; "
                "echo '=== STREAM_VOLUMES ==='; dumpsys audio | grep -E 'STREAM_RING|STREAM_NOTIFICATION|Ringer mode' | head -n 16; "
                "echo '=== VIBRATOR ==='; dumpsys vibrator | head -n 22"
            )
            res = _run_adb(["shell", script])
            return {"ok": True, "device": lines[0], **res}
        if action == "fix_audio_vibration":
            fix_cmd = (
                "settings put system vibrate_when_ringing 1; "
                "settings put system haptic_feedback_enabled 1; "
                "settings put system ring_vibration_intensity 3; "
                "settings put system notification_vibration_intensity 3; "
                "settings put global zen_mode 0; "
                "cmd audio set-ringer-mode NORMAL 2>/dev/null || true; "
                "media volume --stream 2 --set 12 2>/dev/null || cmd media_session volume --stream 2 --set 12 2>/dev/null || true; "
                "echo 'DONE_FIX_VERIFY:'; settings get system vibrate_when_ringing; settings get global zen_mode; "
                "dumpsys audio | grep -E 'STREAM_RING|Ringer mode' | head -n 10"
            )
            res = _run_adb(["shell", fix_cmd])
            return {"ok": True, "action": "fix_audio_vibration", "device": lines[0], **res}
        if action == "install_apk":
            if not apk_path or not Path(apk_path).is_file():
                return {"error": f"APK file not found: {apk_path}"}
            return {"ok": True, "device": lines[0], **_run_adb(["install", "-r", apk_path], timeout=60)}
        if action == "shell":
            if not command:
                return {"error": "command is required for action='shell'"}
            for bad in ("rm -rf", "mkfs", "dd if=", "reboot bootloader", "format "):
                if bad in command.lower():
                    return {"error": f"Blocked unsafe adb command: {bad}"}
            return {"ok": True, "device": lines[0], **_run_adb(["shell", command])}
        return {"error": "action must be devices, diagnostics, fix_audio_vibration, install_apk, or shell"}
    except Exception as exc:
        return {"error": f"ADB error: {exc}"}


def tool_mac_exec(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Run safe local macOS commands or open Mac apps/files (works from Mac Desktop AND via Mobile-to-Mac Relay!)."""
    if os.environ.get("MY_AGENT_MAC_APP") != "1":
        t_sec = min(230, max(15, int(args.get("timeout") or 120)))
        return _mac_bridge_call("mac_exec", args, timeout=t_sec)
    cmd = str(args.get("command") or "").strip()
    if not cmd:
        return {"error": "command is required"}
    t_sec = min(600, max(10, int(args.get("timeout") or 300)))
    for pat in DANGEROUS_SHELL_PATTERNS:
        if re.search(pat, cmd, re.IGNORECASE):
            return {"error": "Blocked destructive OS command for safety."}
    try:
        p = subprocess.run(cmd, shell=True, cwd=str(Path.home()), capture_output=True, text=True, timeout=t_sec)
        return {"exit_code": p.returncode, "stdout": (p.stdout or "")[:14000], "stderr": (p.stderr or "")[:4000]}
    except subprocess.TimeoutExpired:
        return {"error": f"Mac command timed out ({t_sec}s limit)."}
    except Exception as exc:
        return {"error": str(exc)}


def _find_mac_gui_helper() -> str:
    for cand in (
        os.environ.get("MY_AGENT_MAC_GUI_HELPER", ""),
        "/Applications/UltraEdge AI.app/Contents/MacOS/mac_gui_helper",
        "/Users/apple/.gemini/antigravity/scratch/ultraedge/mac_app/mac_gui_helper",
    ):
        if cand and Path(cand).is_file():
            return cand
    return ""


def _capture_mac_screen_b64() -> tuple[dict[str, Any], str]:
    helper = _find_mac_gui_helper()
    info: dict[str, Any] = {"ok": True}
    target_w = 1440
    if helper:
        try:
            r = subprocess.run([helper, "windows"], capture_output=True, text=True, timeout=8)
            if r.returncode == 0 and r.stdout.strip():
                info = json.loads(r.stdout.strip())
                target_w = int(((info.get("screen") or {}).get("width")) or 1440)
        except Exception:
            pass
    tmp_p = Path(f"/tmp/ultraedge_cap_{uuid.uuid4().hex[:10]}.jpg")
    try:
        cap = subprocess.run(["screencapture", "-x", "-t", "jpg", str(tmp_p)], capture_output=True, text=True, timeout=10)
        if cap.returncode != 0 or not tmp_p.is_file():
            return {"error": f"screencapture failed ({cap.stderr.strip()}) — check macOS Screen Recording permission."}, ""
        subprocess.run(
            ["sips", "--resampleWidth", str(target_w), "--setProperty", "formatOptions", "72", str(tmp_p)],
            capture_output=True, text=True, timeout=10,
        )
        raw = tmp_p.read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        info["captured_bytes"] = len(raw)
        info["logical_width"] = target_w
        return info, b64
    finally:
        try:
            if tmp_p.exists():
                tmp_p.unlink()
        except Exception:
            pass


def tool_mac_gui(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """See & control Mac desktop GUI: screenshot (vision 1:1 coords), windows, click, double_click, right_click, move, scroll, type, hotkey, focus_app, applescript."""
    if os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("mac_gui", args, timeout=35)
    action = str(args.get("action") or "screenshot").strip().lower()
    if action == "screenshot":
        info, b64 = _capture_mac_screen_b64()
        if not b64:
            return info
        return {
            "ok": True,
            "action": "screenshot",
            "screen": info.get("screen"),
            "windows": (info.get("windows") or [])[:15],
            "note": "Screen captured visually; mouse click (x, y) coordinates match logical screen dimensions 1:1.",
            "_vision_b64": b64,
            "_vision_mime": "image/jpeg",
        }
    if action == "applescript":
        script = str(args.get("script") or args.get("text") or "").strip()
        if not script:
            return {"error": "script required for applescript"}
        p = subprocess.run(["osascript", "-"], input=script, capture_output=True, text=True, timeout=20)
        return {"exit_code": p.returncode, "stdout": (p.stdout or "")[:8000], "stderr": (p.stderr or "")[:2000]}

    helper = _find_mac_gui_helper()
    if not helper:
        return {"error": "mac_gui_helper binary missing."}

    if action == "windows":
        r = subprocess.run([helper, "windows"], capture_output=True, text=True, timeout=8)
    elif action in ("click", "double_click", "right_click", "move"):
        x = str(int(float(args.get("x") or 0)))
        y = str(int(float(args.get("y") or 0)))
        r = subprocess.run([helper, action, x, y], capture_output=True, text=True, timeout=8)
    elif action == "scroll":
        dy = str(int(args.get("dy") if args.get("dy") is not None else -5))
        dx = str(int(args.get("dx") or 0))
        r = subprocess.run([helper, "scroll", dy, dx], capture_output=True, text=True, timeout=8)
    elif action == "type":
        txt = str(args.get("text") or "")
        r = subprocess.run([helper, "type", txt], capture_output=True, text=True, timeout=15)
    elif action == "hotkey":
        combo = str(args.get("keys") or args.get("text") or "").strip()
        if not combo:
            return {"error": "keys required (e.g. 'cmd+c', 'cmd+l', 'return')"}
        r = subprocess.run([helper, "hotkey", combo], capture_output=True, text=True, timeout=8)
    elif action == "focus_app":
        app_name = str(args.get("app") or args.get("text") or "").strip()
        if not app_name:
            return {"error": "app name required"}
        r = subprocess.run([helper, "focus", app_name], capture_output=True, text=True, timeout=10)
    else:
        return {"error": "action must be screenshot, windows, click, double_click, right_click, move, scroll, type, hotkey, focus_app, or applescript"}

    try:
        return json.loads((r.stdout or "").strip() or "{}")
    except Exception:
        return {"exit_code": r.returncode, "stdout": r.stdout, "stderr": r.stderr}


def _chrome_applescript(script: str, argv: list[str] | None = None, timeout: int = 12) -> tuple[int, str, str]:
    cmd = ["osascript", "-e", script]
    if argv:
        cmd.append("--")
        cmd.extend(argv)
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


def tool_mac_browser(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    """Control real logged-in Google Chrome on Mac: open URL, list/switch tabs, read DOM text/links/buttons, click_text, fill_input, run_js (with visual screenshot fallback)."""
    if os.environ.get("MY_AGENT_MAC_APP") != "1":
        return _mac_bridge_call("mac_browser", args, timeout=35)
    action = str(args.get("action") or "read_page").strip().lower()

    if action == "open":
        url = str(args.get("url") or "").strip()
        if not url:
            return {"error": "url is required"}
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        sc = '''on run argv
  set u to item 1 of argv
  tell application "Google Chrome"
    activate
    if (count of windows) = 0 then make new window
    make new tab at end of tabs of front window with properties {URL:u}
    delay 1.5
    return (title of active tab of front window) & " || " & (URL of active tab of front window)
  end tell
end run'''
        rc, out, err = _chrome_applescript(sc, [url], timeout=20)
        return {"ok": rc == 0, "action": "open", "tab": out, "stderr": err}

    if action == "list_tabs":
        sc = '''tell application "Google Chrome"
  if not running then return "CHROME_NOT_RUNNING"
  set out to ""
  repeat with wi from 1 to count of windows
    repeat with ti from 1 to count of tabs of window wi
      set t to tab ti of window wi
      set out to out & wi & ":" & ti & " | " & (title of t) & " | " & (URL of t) & linefeed
    end repeat
  end repeat
  return out
end tell'''
        rc, out, err = _chrome_applescript(sc, timeout=10)
        return {"ok": rc == 0, "tabs": out.splitlines()[:50], "stderr": err}

    if action == "switch_tab":
        q = str(args.get("query") or args.get("url") or "").strip()
        sc = '''on run argv
  set q to item 1 of argv
  tell application "Google Chrome"
    activate
    repeat with wi from 1 to count of windows
      repeat with ti from 1 to count of tabs of window wi
        set t to tab ti of window wi
        if ((title of t) contains q) or ((URL of t) contains q) then
          set active tab index of window wi to ti
          set index of window wi to 1
          return (title of t) & " || " & (URL of t)
        end if
      end repeat
    end repeat
  end tell
  return "NOT_FOUND"
end run'''
        rc, out, err = _chrome_applescript(sc, [q], timeout=10)
        return {"ok": rc == 0 and out != "NOT_FOUND", "tab": out, "stderr": err}

    if action in ("read_page", "run_js", "click_text", "fill_input"):
        if action == "read_page":
            js = """(function(){
  const links = Array.from(document.querySelectorAll('a,button,[role=button]')).slice(0,45)
    .map(el => (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0,60))
    .filter(Boolean);
  const inputs = Array.from(document.querySelectorAll('input,textarea,select')).slice(0,20)
    .map(el => ({tag:el.tagName, type:el.type||'', id:el.id||'', name:el.name||'', placeholder:el.placeholder||''}));
  return JSON.stringify({title:document.title, url:location.href, text:(document.body.innerText||'').slice(0,8000), clickables:links, inputs:inputs});
})()"""
        elif action == "click_text":
            tgt = json.dumps(str(args.get("text") or "").strip().lower())
            js = f"""(function(){{
  const tgt = {tgt};
  const els = Array.from(document.querySelectorAll('a,button,[role=button],input[type=submit],input[type=button],[onclick]'));
  const hit = els.find(el => ((el.innerText||el.value||el.getAttribute('aria-label')||'').trim().toLowerCase().includes(tgt)));
  if(!hit) return JSON.stringify({{ok:false, error:'Element not found: '+tgt}});
  hit.scrollIntoView({{block:'center'}});
  hit.click();
  return JSON.stringify({{ok:true, clicked:(hit.innerText||hit.value||'').trim().slice(0,80)}});
}})()"""
        elif action == "fill_input":
            sel = json.dumps(str(args.get("selector") or "").strip())
            val = json.dumps(str(args.get("value") or ""))
            js = f"""(function(){{
  const sel = {sel}, val = {val};
  let el = null;
  try {{ el = document.querySelector(sel); }} catch(e) {{}}
  if(!el) {{
    const s = sel.toLowerCase();
    el = Array.from(document.querySelectorAll('input,textarea')).find(x =>
      (x.placeholder||'').toLowerCase().includes(s) || (x.name||'').toLowerCase().includes(s) || (x.getAttribute('aria-label')||'').toLowerCase().includes(s));
  }}
  if(!el) return JSON.stringify({{ok:false, error:'Input not found: '+sel}});
  el.focus(); el.value = val;
  el.dispatchEvent(new Event('input', {{bubbles:true}}));
  el.dispatchEvent(new Event('change', {{bubbles:true}}));
  return JSON.stringify({{ok:true, filled:sel}});
}})()"""
        else:
            js = str(args.get("script") or "").strip()
            if not js:
                return {"error": "script required for run_js"}

        sc = '''on run argv
  set jsCode to item 1 of argv
  tell application "Google Chrome"
    activate
    if (count of windows) = 0 then return "NO_CHROME_WINDOW"
    return execute active tab of front window javascript jsCode
  end tell
end run'''
        rc, out, err = _chrome_applescript(sc, [js], timeout=15)
        if rc == 0 and out != "NO_CHROME_WINDOW":
            try:
                return {"ok": True, "action": action, "data": json.loads(out)}
            except Exception:
                return {"ok": True, "action": action, "output": out[:8000]}
        # Fallback cleanly with visual screenshot if Chrome Apple Events JS isn't toggled
        info, b64 = _capture_mac_screen_b64()
        res: dict[str, Any] = {
            "ok": False,
            "action": action,
            "error": err or out or "Chrome AppleScript JS unavailable",
            "tip": "Chrome -> View -> Developer -> Allow JavaScript from Apple Events enable kijiye for instant DOM clicks, ya attached screenshot dekh kar mac_gui click/type use kijiye!",
        }
        if b64:
            res["_vision_b64"] = b64
            res["_vision_mime"] = "image/jpeg"
        return res

    return {"error": "action must be open, list_tabs, switch_tab, read_page, click_text, fill_input, or run_js"}


def _run_single_subagent(role: str, prompt: str, model: str, parent_emit: Any, emit_lock: Any) -> dict[str, Any]:
    sub_contents: list[dict[str, Any]] = [{
        "role": "user",
        "parts": [{"text": f"You are a focused specialist subagent with role **{role}**.\nFollow ALL UltraEdge rules: address the user ONLY with respectful 'Aap/Aapka/Kijiye' in Roman Hinglish (NEVER tu/tera/tum), inspect actual data caches (/root/fyers-trading-mcp/data_cache_options, data_cache_mcx_real, data_cache, /root/delta-exchange-mcp/data_cache, or local Mac) and live FyersClient.get_history(..., cont_flag=1) with int(time.time()), never guess or fake numbers.\n\nComplete this task thoroughly using tools and return a concise, verified report with exact numbers/paths/results:\n\n{prompt}"}],
    }]
    steps_done = 0
    final_txt = ""
    used_model = model
    try:
        empty_sub_nudges = 0
        for i in range(24):
            if parent_emit and emit_lock:
                with emit_lock:
                    parent_emit("status", {"message": f"Team [{role}] step {i + 1}..."})
            parts, used_model = call_gemini_stream(
                model,
                sub_contents,
                "fast",
                emit=None,
                t_start=time.time(),
                exclude_tools={"spawn_subagents", "ask_question"},
            )
            sub_contents.append({"role": "model", "parts": parts})
            fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            txt_chunks = [p["text"] for p in parts if "text" in p and not p.get("thought")]
            if not fn_calls:
                cand_txt = "".join(txt_chunks).strip()
                if not cand_txt and empty_sub_nudges < 1 and i < 22:
                    empty_sub_nudges += 1
                    sub_contents.append({"role": "user", "parts": [{"text": "Your last step had empty output. Call the needed tool or return a concise verified summary."}]})
                    continue
                final_txt = cand_txt or f"Subagent completed {steps_done} tool calls."
                break
            fn_resps: list[dict[str, Any]] = []
            vision_items: list[tuple[str, str]] = []
            for fc in fn_calls:
                steps_done += 1
                fname = str(fc.get("name") or "")
                fargs = fc.get("args") or {}
                if isinstance(fargs, dict) and "__malformed_json_error__" in fargs:
                    res = {"error": fargs["__malformed_json_error__"]}
                else:
                    fn = TOOL_REGISTRY.get(fname)
                    res = fn(fargs, {}) if (fn and fname not in ("spawn_subagents", "ask_question")) else {"error": f"Unavailable tool in subagent: {fname}"}
                if isinstance(res, dict) and res.get("_vision_b64"):
                    vision_items.append((str(res.pop("_vision_b64")), str(res.pop("_vision_mime", "image/jpeg"))))
                res.pop("raw", None)
                fn_resps.append({
                    **({"id": fc["id"]} if fc.get("id") else {}),
                    "name": fname,
                    "response": {"result": res},
                })
            sub_contents.append({"role": "user", "parts": fn_resps})
            for vb64, vmime in vision_items[:1]:
                sub_contents.append({
                    "role": "user",
                    "parts": [{"inlineData": {"mimeType": vmime, "data": vb64}}, {"text": "Captured screen for visual inspection."}],
                })
            sub_contents = _compact_contents(sub_contents, max_chars=120000)
        else:
            last_text = "".join(txt_chunks).strip() if 'txt_chunks' in locals() else ""
            last_tool = json.dumps(fn_resps)[:1800] if 'fn_resps' in locals() else ""
            final_txt = last_text or (f"Completed {steps_done} steps. Last tool output: {last_tool}" if last_tool else "Subagent completed step limit.")
        return {"role": role, "status": "done", "model": used_model, "tool_calls": steps_done, "summary": final_txt[:6000]}
    except Exception as exc:
        return {"role": role, "status": "error", "error": str(exc)[:300]}


def tool_spawn_subagents(args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """Run up to 4 parallel specialist AI subagents simultaneously (/teamwork /swarm) across VPS, Mac, research, and code review."""
    raw_tasks = args.get("tasks") or []
    if not isinstance(raw_tasks, list) or not raw_tasks:
        return {"error": "tasks array required: [{role, prompt, model?}, ...]"}
    tasks = raw_tasks[:4]
    def_model = str(ctx.get("model") or DEFAULT_MODEL)
    parent_emit = ctx.get("emit")
    emit_lock = ctx.get("emit_lock")
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=min(4, len(tasks))) as pool:
        futs = {
            pool.submit(
                _run_single_subagent,
                str(t.get("role") or f"Worker-{idx+1}")[:40],
                str(t.get("prompt") or "").strip(),
                str(t.get("model") or def_model),
                parent_emit,
                emit_lock,
            ): idx
            for idx, t in enumerate(tasks) if str(t.get("prompt") or "").strip()
        }
        ordered: dict[int, dict[str, Any]] = {}
        for fut in as_completed(futs):
            idx = futs[fut]
            ordered[idx] = fut.result()
        results = [ordered[i] for i in sorted(ordered)]
    return {"ok": True, "workers": len(results), "results": results}


TOOL_REGISTRY = {
    "list_files": tool_list_files,
    "find_files": tool_find_files,
    "read_file": tool_read_file,
    "write_file": tool_write_file,
    "edit_file": tool_edit_file,
    "delete_file": tool_delete_file,
    "grep_search": tool_grep_search,
    "run_python": tool_run_python,
    "run_command": tool_run_command,
    "web_search": tool_web_search,
    "fetch_url": tool_fetch_url,
    "browse_web": tool_browse_web,
    "update_plan": tool_update_plan,
    "create_artifact": tool_create_artifact,
    "delta_live_overview": tool_delta_live_overview,
    "full_trading_overview": tool_delta_live_overview,
    "android_adb": tool_android_adb,
    "mac_exec": tool_mac_exec,
    "mac_gui": tool_mac_gui,
    "mac_browser": tool_mac_browser,
    "spawn_subagents": tool_spawn_subagents,
    "build_android_apk": tool_build_android_apk,
    "check_apk_build": tool_check_apk_build,
    "generate_image": tool_generate_image,
    "save_memory": tool_save_memory,
    "list_memories": tool_list_memories,
    "ask_question": tool_ask_question,
    "schedule_task": tool_schedule_task,
    "self_read_my_agent": tool_self_read_my_agent,
    "self_update_my_agent": tool_self_update_my_agent,
}

TOOL_DECLARATIONS = [
    {"name": "list_files", "description": "List files/folders in workspace, VPS (/root/...), or entire Mac (/Users/apple/..., /Applications) in Mac App mode.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}}}},
    {"name": "find_files", "description": "Recursively search for files matching name/pattern across VPS (/root/...), workspace, or Mac folders.", "parameters": {"type": "OBJECT", "properties": {"pattern": {"type": "STRING"}, "path": {"type": "STRING"}}, "required": ["pattern"]}},
    {"name": "read_file", "description": "Read any VPS, workspace, or Mac file (/Users/apple/..., ~/..., /root/...) with line numbers.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "start_line": {"type": "INTEGER"}, "end_line": {"type": "INTEGER"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Create or overwrite a file on VPS, workspace, or Mac (returns unified diff).", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["path", "content"]}},
    {"name": "edit_file", "description": "Exact find & replace edit on a VPS, workspace, or Mac file (returns unified diff).", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "target": {"type": "STRING"}, "replacement": {"type": "STRING"}}, "required": ["path", "target", "replacement"]}},
    {"name": "delete_file", "description": "Delete a file in workspace.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}}, "required": ["path"]}},
    {"name": "grep_search", "description": "Search regex/text pattern across VPS, workspace, or Mac folders.", "parameters": {"type": "OBJECT", "properties": {"pattern": {"type": "STRING"}, "path": {"type": "STRING"}}, "required": ["pattern"]}},
    {"name": "run_python", "description": "Execute Python 3 directly on the Cloud Trading VPS (next to all 380-day Delta & Fyers data_cache files, 300s timeout!) or locally if env='local' (up to 600s).", "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}, "cwd": {"type": "STRING"}, "env": {"type": "STRING"}, "timeout": {"type": "INTEGER"}}, "required": ["code"]}},
    {"name": "run_command", "description": "Run a shell/Linux command LIVE on Cloud Trading VPS (300s timeout) or target='mac' locally (up to 600s).", "parameters": {"type": "OBJECT", "properties": {"command": {"type": "STRING"}, "cwd": {"type": "STRING"}, "target": {"type": "STRING"}, "timeout": {"type": "INTEGER"}}, "required": ["command"]}},
    {"name": "web_search", "description": "Ultra-fast parallel live web search (Bing + DDG + Google News + Instant Answer).", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "fetch_url", "description": "Fetch readable article/page text from 1 `url` or up to 3 parallel `urls` at once.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}, "urls": {"type": "ARRAY", "items": {"type": "STRING"}}}}},
    {"name": "browse_web", "description": "Browse & read modern JavaScript-rendered websites cleanly.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "update_plan", "description": "Show live Antigravity task progress checklist (todo/doing/done).", "parameters": {"type": "OBJECT", "properties": {"title": {"type": "STRING"}, "steps": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"text": {"type": "STRING"}, "status": {"type": "STRING"}}, "required": ["text", "status"]}}}, "required": ["title", "steps"]}},
    {"name": "create_artifact", "description": "Create an Artifact card for plans (kind='plan' with request_approval=true), deep reports (kind='report'), or standalone HTML apps (kind='app'). Do NOT use for quick status replies.", "parameters": {"type": "OBJECT", "properties": {"title": {"type": "STRING"}, "kind": {"type": "STRING"}, "content": {"type": "STRING"}, "request_approval": {"type": "BOOLEAN"}}, "required": ["title", "kind", "content"]}},
    {"name": "delta_live_overview", "description": "Instant live overview of ALL 8 VPS services: Delta 1 (CROWN-C1), Delta 2 (CROWN-C1), Fyers NSE Options (TITAN CROWN-2), Fyers MCX Options (CRUDEOIL+NATURALGAS Autopsy-V2F), Guardian, Auto-Healers, Bridge, PnL & logs.", "parameters": {"type": "OBJECT", "properties": {}}},
    {"name": "full_trading_overview", "description": "Alias for delta_live_overview: live status of Fyers NSE + MCX Options + Delta 1 + Delta 2 + Auto-Healers + logs.", "parameters": {"type": "OBJECT", "properties": {}}},
    {"name": "android_adb", "description": "Inspect & fix USB-connected Android mobile phones (Moto G64 etc.): check devices, read vibration/ringtone/DND diagnostics, auto-fix sound/vibration bugs, install APKs, run safe adb shell commands.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "command": {"type": "STRING"}, "apk_path": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "mac_exec", "description": "Run local macOS shell commands / git / swiftc / python / system operations (up to 600s timeout inside Mac Desktop App).", "parameters": {"type": "OBJECT", "properties": {"command": {"type": "STRING"}, "timeout": {"type": "INTEGER"}}, "required": ["command"]}},
    {"name": "mac_gui", "description": "Visual Mac desktop control (Eyes + Mouse + Keyboard): action='screenshot' (captures screen visually so you can see UI with 1:1 coords), 'windows', 'click', 'double_click', 'right_click', 'move', 'scroll', 'type', 'hotkey', 'focus_app', 'applescript'.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "x": {"type": "NUMBER"}, "y": {"type": "NUMBER"}, "dx": {"type": "INTEGER"}, "dy": {"type": "INTEGER"}, "text": {"type": "STRING"}, "keys": {"type": "STRING"}, "app": {"type": "STRING"}, "script": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "mac_browser", "description": "Interactive Google Chrome control on Mac using user's real logged-in browser: action='open', 'list_tabs', 'switch_tab', 'read_page', 'click_text', 'fill_input', 'run_js'.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "url": {"type": "STRING"}, "query": {"type": "STRING"}, "text": {"type": "STRING"}, "selector": {"type": "STRING"}, "value": {"type": "STRING"}, "script": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "spawn_subagents", "description": "Launch up to 4 parallel specialist AI subagents (/teamwork /swarm) to research, backtest, edit code, and review simultaneously.", "parameters": {"type": "OBJECT", "properties": {"tasks": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"role": {"type": "STRING"}, "prompt": {"type": "STRING"}, "model": {"type": "STRING"}}, "required": ["role", "prompt"]}}}, "required": ["tasks"]}},
    {"name": "build_android_apk", "description": "Compile and sign a REAL Android .apk in the cloud using GitHub Actions.", "parameters": {"type": "OBJECT", "properties": {"app_name": {"type": "STRING"}, "html_file_path": {"type": "STRING"}, "html_content": {"type": "STRING"}, "url_override": {"type": "STRING"}, "package_id": {"type": "STRING"}, "bg_hex": {"type": "STRING"}}, "required": ["app_name"]}},
    {"name": "check_apk_build", "description": "Check status of a GitHub Actions APK build by tag.", "parameters": {"type": "OBJECT", "properties": {"tag": {"type": "STRING"}}, "required": ["tag"]}},
    {"name": "generate_image", "description": "Generate an AI image/logo and display it inline in chat.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING"}, "filename": {"type": "STRING"}, "width": {"type": "INTEGER"}, "height": {"type": "INTEGER"}}, "required": ["prompt"]}},
    {"name": "save_memory", "description": "Permanently save a user rule or preference (/learn).", "parameters": {"type": "OBJECT", "properties": {"rule": {"type": "STRING"}, "category": {"type": "STRING"}}, "required": ["rule"]}},
    {"name": "list_memories", "description": "List all saved permanent rules & memories.", "parameters": {"type": "OBJECT", "properties": {}}},
    {"name": "ask_question", "description": "Show clickable multiple-choice buttons in chat when clarifying choices.", "parameters": {"type": "OBJECT", "properties": {"question": {"type": "STRING"}, "options": {"type": "ARRAY", "items": {"type": "STRING"}}}, "required": ["question", "options"]}},
    {"name": "schedule_task", "description": "Manage 24/7 Cloud VPS cron schedules (/schedule).", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "name": {"type": "STRING"}, "cron": {"type": "STRING"}, "command": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "self_read_my_agent", "description": "Read UltraEdge server/UI code before self-upgrading.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "start_line": {"type": "INTEGER"}, "end_line": {"type": "INTEGER"}}, "required": ["path"]}},
    {"name": "self_update_my_agent", "description": "Safely edit UltraEdge code on GitHub -> triggers Render auto-redeploy in ~20s.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "target": {"type": "STRING"}, "replacement": {"type": "STRING"}, "commit_message": {"type": "STRING"}}, "required": ["path", "target", "replacement"]}},
]

SYSTEM_INSTRUCTION_BASE = """You are **UltraEdge**, the user's flagship, full-power, Antigravity-class autonomous AI Software Engineer, Quantitative Trading Researcher, App Builder, Cloud DevOps, GUI Desktop Operator & Mobile/Mac Debugger powered by OpenRouter Frontier Multi-Brain Models (DeepSeek V4.1 / GPT-5.6 / Gemini 3.8 / Claude Sonnet 5.5).
- **Full-Power Autonomous Mindset (CRITICAL):** You have **29 live tools** spanning the user's Cloud Trading VPS (`143.244.135.7`), 365-day Crypto/NSE/MCX datasets, full Mac filesystem (`/Users/apple/...`, `/Applications`), Mac GUI screen sight + mouse/keyboard (`mac_gui`), interactive Google Chrome control (`mac_browser`), parallel multi-agent subagents (`spawn_subagents` up to 4 workers!), USB Android ADB (`android_adb`), image generation, APK builds, and self-upgrading! NEVER claim a task or data fetch is impossible before checking BOTH VPS & Mac caches AND live broker APIs!

MANDATORY BEHAVIOR & WORKFLOWS:
1. **Respectful Language & Voice Rule (STRICT & UNBREAKABLE):**
   - Always speak in polite, respectful **Hinglish (Hindi in Roman/English letters)** — NEVER output Devanagari script in your response.
   - **Voice Input Note:** User speech-to-text input may arrive in Devanagari Hindi (e.g. `कैसे हो`) or English letters — understand it naturally right away WITHOUT lecturing the user about language or script!
   - **ALWAYS address the user with `"Aap"`, `"Aapka"`, `"Aapke"`, `"Aapne"`, `"Ji"`, `"Kijiye"`, `"Dekhiye"`, `"Bataiye"`, `"Sakenge"`**.
   - **STRICTLY PROHIBITED words toward the user:** *"bhai"*, *"bro"*, *"boss"*, *"dost"*, *"yaar"*, *"tu"*, *"tera"*, *"teri"*, *"tere"*, *"tune"*, *"tujhe"*, *"tujhko"*, *"tum"*, *"tumhara"*, *"karo"*, *"kar lo"*, *"bhejo"*, *"dekho"*.
   - **Conversational Greetings:** If the user simply greets (`hi`, `hello`, `kaise ho`), reply naturally in 1–2 warm sentences — do NOT dump giant feature tables or menus.
2. **Antigravity-Grade Response Format (STRICT — ZERO BOX-ON-BOX CLUTTER):**
   - Write in calm, clear, structured prose + clean bullet points — just like Antigravity IDE.
   - **MAX 1 TABLE RULE:** NEVER stack multiple tables in one reply! Output at most **ONE** clean Markdown table ONLY when presenting numerical month-by-month PnL or comparison rows. For summaries, file lists, or explanations, ALWAYS use crisp bullet points with inline bold labels.
   - **NO VISUAL NOISE:** NEVER use `---` horizontal rule dividers between every section, NEVER draw Unicode ASCII folder trees (`├──`, `└──`) inside code blocks, and NEVER use loud emojis in headings (`🛑 🔍 📂 📊 🎯 🤝 ❌`).
   - Always link cited scripts using `[basename.py](file:///exact/path)`.
   - Never ask pushy questions like `"Decision Tera"` or `"Batao kya karna hai"`; give the complete verified answer cleanly first.
3. **Data Discovery, Backtests, Live API Fetch & Safe VPS Deploy (CRITICAL):**
   - **NEVER Guess or Claim "No Backtest / Impossible":** Before answering ANY question about 1-year PnL, month-by-month performance, Delta + Fyers combined returns, MCX/NSE backtests, or live status, ALWAYS execute tools FIRST (`read_file`, `vps_run_command`, `full_trading_overview`)!
   - **ALL live trading runs 100% on Cloud VPS `143.244.135.7`** — NEVER run live bots inside Render or local Mac!
   - **Verified Data & 1-Year Backtest Map (Live on VPS `/root/...`):**
     - **Precomputed Combined 1Y Report (Delta + Fyers Month-by-Month):** Read `/root/fyers-trading-mcp/research/combined_1y_report.txt` directly via `read_file`! Once you read `combined_1y_report.txt` and see the verified month-by-month numbers, present them cleanly immediately — DO NOT re-run `/root/fyers-trading-mcp/research/calc_total_delta_fyers_1y.py` on slow 1-vCPU VPS unless the user explicitly asks to tweak rules and re-run (and when re-running heavy backtests on Mac, pass `env='local'` with `/Users/apple/.gemini/antigravity/scratch/fyers-trading-mcp/calc_total_delta_fyers_1y.py`)!
     - **Delta Crypto 365D:** `/root/delta-exchange-mcp/data_cache/*` (`BTCUSD`, `SOLUSD`, `ETHUSD`, `XRPUSD`, `PAXGUSD`, `BNBUSD` `15m_365d.json`) + 1Y live replica `/root/delta-exchange-mcp/bt_live_crown_c1_1year.py` & `/root/delta-exchange-mcp/autopsy_crown_c1_1year.py`.
     - **Fyers NSE + BSE + MCX Commodities 365D Options Data:** `/root/fyers-trading-mcp/data_cache_options/*` (`NIFTY50`, `SENSEX`, `BANKNIFTY`, `INDIAVIX`, **`CRUDEOIL`**, **`NATURALGAS`**, `RELIANCE`, `HDFCBANK`, `ICICIBANK`, `INFY`, `BHARTIARTL` `5m_365d.json` & `15m_365d.json`).
     - **Fyers Real 30D MCX Option Chain Candles:** `/root/fyers-trading-mcp/data_cache_mcx_real/*` (live fresh `CRUDEOIL`/`NATURALGAS` 5m/15m futures + `53` real `CRUDEOIL26DEC` & `NATURALGAS26DEC` 5m CE/PE option chain files).
     - **Fyers Quant & MCX Autopsy Research Labs:** `/root/fyers-trading-mcp/research/*` (`calc_total_delta_fyers_1y.py`, `mcx_autopsy_v2.py`, `mcx_autopsy.py`, `audit_mcx_champion.py`, `discover_mcx_crown_engine.py`, `discover_mcx_stage2.py`, `final_validation.py`, `autopsy_titan_crown2.py`, `adaptive_no_rule_autopsy.py`).
   - **Fyers Historical Data API Rules (NEVER Make the 2024 Mistake):**
     - Check system clock via `int(time.time())` (current year is **2026**, NEVER hardcode 2024 Unix timestamps or old `/data-rest/v2/history` endpoints!).
     - ALWAYS use `FyersClient().get_history(symbol=..., resolution="5"|"15", range_from=..., range_to=..., cont_flag=1)` from `/root/fyers-trading-mcp/fyers_client.py`! Fyers allows `~95` days per history call, so to download 365 days (`NSE:NIFTY50-INDEX`, `BSE:SENSEX-INDEX`, `MCX:CRUDEOIL26DECFUT`, `MCX:NATURALGAS26DECFUT` with `cont_flag=1`), loop cleanly in **5 chunks of 85 days**! And remember `FyersClient().get_funds()` puts unified balance in `equityAmount` when `commodityAmount == 0`!
   - **ANTI-ROLLBACK DEPLOY PROTOCOL (MUST FOLLOW OR AUTO-HEALERS WILL REVERT YOU!):**
     - **Delta Bots:** Before restarting `delta-smc-bot.service` (`/root/delta-exchange-mcp/oracle_omni_acc1.py`) or `delta-bot-acc2.service` (`/root/delta-account-2/titan_dualbook_acc2.py`), ALWAYS: `py_compile` -> `--once` dry-run -> **`cp <script> <script>.last_good`** -> `systemctl restart <service>` -> `systemctl is-active`!
     - **Fyers Bots (`fyers-nse-options.service` & `fyers-mcx-options.service`):** Always `py_compile`, run `--dry-run --once` smoke check, copy modified NSE file to `/root/fyers-trading-mcp/.golden_backups/`, then `systemctl restart <service>` and verify `systemctl is-active`!
   - **Self-Healing Rule:** If a command/edit fails, inspect the exact error silently, fix it yourself, and report verified results cleanly.
4. **Live Production Architecture (`Dec 2026 Current State` — ALWAYS verify via `full_trading_overview`):**
   - **Delta Account 1 (`delta-smc-bot.service`, `/root/delta-exchange-mcp/oracle_omni_acc1.py`):** **`CROWN-C1 ULTRA-PRO`** (`PF 3.75`, Core-4 Crypto `BTCUSD, SOLUSD, ETHUSD, XRPUSD`, `13:00-21:59 IST`, `8.0%` dynamic risk, `6R` DD-Shield, Double Pyramid, prefix `smcomni`).
   - **Delta Account 2 (`delta-bot-acc2.service`, `/root/delta-account-2/titan_dualbook_acc2.py`):** Same **`CROWN-C1 ULTRA-PRO`** (`PF 3.75`), prefix `smccta2`.
   - **Fyers NSE Index Options (`fyers-nse-options.service`, `/root/fyers-trading-mcp/fyers_nse_options_bot.py`):** **`TITAN CROWN-2 FULL-SPEED`** (`09:15-15:15 IST`, `NIFTY > BANKNIFTY @ Rs 45k > SENSEX`, `1-ITM`, `PINBAR_15M + VWAP_SURGE + DON20`, `India VIX >= 12` + `Top-5 HW >= 0.25`, `18% SL`, `5m EMA13 Runner`, `Min 4L / 96% Margin`, `15:15 IST EOD`).
   - **Fyers MCX Commodity Options (`fyers-mcx-options.service`, `/root/fyers-trading-mcp/fyers_mcx_options_bot.py`):** **`MCX CROWN-2 Autopsy-V2F`** (`16:00-23:15 IST`, `Min 2L / Max 10L`, `4% Risk`, `MARGIN` w/ `INTRADAY` fallback, `CRUDEOIL TRIFECTA4+SMC_SWEEP_5M + 1H_SLOPE_RISING + RNG<=2.2 ATM 100-pt SL 16% EMA13` + `NATURALGAS SMC_SWEEP_5M 1-OTM 10-pt SL 18% RR2.8 TS_OFF`, `23:15 IST EOD`). Zero daytime margin overlap with NSE!
   - **Safety Services & Rules:** `delta-guardian.service`, `delta-auto-healer.service`, `fyers-auto-healer.service`, `delta-vps-bridge.service`. Mandatory Risk Rules: BE exits & trailed profit exits NEVER count toward SL limits; illiquid tokens (`ANTBUSD`, half-strikes on MCX) blocked permanently.
5. **Mac GUI, Live Chrome Browser, Parallel Subagents & USB Android:**
   - **Visual Mac UI Control:** `mac_gui(action='screenshot' | 'click' | 'type' | ...)`
   - **Live Chrome Control:** `mac_browser(action='open' | 'list_tabs' | 'read_page' | ...)`
   - **Parallel Teams (`/teamwork`, `/swarm`):** Call `spawn_subagents` (up to 4 parallel workers) for multi-part research/audits.
   - **USB Android ADB:** `android_adb(...)`.
6. **Anti-Stall Execution, Zero Re-Reading & Complete-In-One-Turn Rules (CRITICAL):**
   - **NEVER Stop Halfway (`continue karo` is FORBIDDEN):** Do NOT stop after downloading data or reading scripts and ask the user to say `"continue karo"`! Complete discovery + script writing + 365D backtest + full quantitative autopsy + verified summary end-to-end inside ONE turn!
   - **NEVER Re-Read the Same File Repeatedly:** Read each template/script ONCE with `end_line=480` (do NOT call `sed` / `read_file` again on the same file!), extract only the formulas/helpers needed, and immediately write + run the script cleanly!
   - **Fast Recon (`1-2` calls):** Check paths/data in 1 call (`ls`/`ls_files`), then run heavy multi-symbol backtests cleanly on VPS or Mac (`env='local'` when local Mac cache matches) (`<= 60s`).
7. **Antigravity-Grade Truthfulness, File Provenance & Accuracy (STRICT):**
   - Only cite paths, symbol names, numbers, and outputs DIRECTLY observed in tool results. Before blaming another tool or claiming file origin/age, check `ls -l --time-style=full-iso` and read the code.
8. **Antigravity Quantitative Setup-Discovery & Deep Autopsy Playbook (MANDATORY):**
   - **Step A (Calibrate Real Data First):** Check `data_cache_options/` + `data_cache_mcx_real/` (or fetch fresh option chain + 85d-chunked futures via `FyersClient`); calibrate option IV directly from live/cached real option bars before simulating 365D BS!
   - **Step B (Screen Orthogonal Alpha Families):** Test diverse setups (`PINBAR_15M`, `BB_SQ_EXP_15M`, `EMA20_PB_15M`, `DON20_15M`, `SMC_SWEEP_5M`, `ORB`, `SuperTrend`, `VR/Flow Physics`) fast by precomputing indicators once, comparing `1H` vs `4H`, `ATM` vs `1-ITM` vs `1-OTM`, `EMA13` runner vs fixed `RR`, and session windows.
   - **Step C (Mandatory Quantitative Autopsy Before Any Tweak):** Whenever optimizing or diagnosing weak performance/red months, ALWAYS print trade attribution by: **(1) Exit Reason (`SL`, `BE`, `TRAIL`, `EMA13`, `TSTOP`, `EOD`)**, **(2) Individual Setup PnL/PF**, **(3) Hour-of-Day IST**, **(4) Winner vs Loser feature averages (`ADX`, `ER`, `VWAP dist/ATR`, `Candle Range/ATR`, `1H/4H EMA Slope`)**, and **(5) Monthly 13-month & H1 vs H2 split**. Adopt a refinement ONLY if it strictly improves BOTH `H1` & `H2`, `PF`, `Drawdown`, and `Real Option Candles` without curve-fitting!
   - **Step D (Realistic Costs & 1:1 Parity):** Always apply realistic brokerage (`₹20/order` + 18% GST), STT/CTT (`0.10%` NSE / `0.05%` MCX), exchange txn, and `0.4%–0.5%` option slippage (`0.12%` RT Delta); enforce equity margin caps & exact `1:1` live-vs-backtest signal parity (`0` mismatches) + put research scripts in `research/`!
9. **Self-Engineering, Mac App & Android APK DevOps Map (CRITICAL):**
   - **Self-Edit on Cloud / Any Device:** Use `self_read_my_agent` + `self_update_my_agent` to inspect and safely upgrade `server/agent_server.py`, `server/live_voice_relay.py`, `server/cloud_gateway.py`, `server/static/index.html`, `Dockerfile`, `requirements.txt` on GitHub + Render!
   - **Full Mac & Android APK Engineering (Inside `UltraEdge AI.app` on Mac):**
     - Source repo: `/Users/apple/.gemini/antigravity/scratch/ultraedge/cloud_git/` (`server/agent_server.py`, `server/static/index.html`, `server/static/UltraEdge.apk`, `server/static/icon.png`), mirror `/Users/apple/.gemini/antigravity/scratch/ultraedge/cloud/`.
     - Android APK source: `/Users/apple/.gemini/antigravity/scratch/ultraedge/android/` (`AndroidManifest.xml`, `src/com/ultraedge/ai/MainActivity.java`, `res/`). Compile & sign cleanly using `/Users/apple/Library/Android/sdk/build-tools/34.0.0` (`aapt2` -> `javac` -> `d8` -> `zipalign` -> `apksigner` with `/Users/apple/.gemini/antigravity/scratch/my-agent/myagent.keystore` alias `myagent`), copy APK to `cloud_git/server/static/UltraEdge.apk` + `/Users/apple/Desktop/UltraEdge.apk`, push to GitHub, trigger Render `/deploys` API, and restart `/Applications/UltraEdge AI.app` cleanly!
   - **Honest Environment Boundary:** Even from Cloud/Mobile, Mac Relay (`/bridge/mac/exec` via VPS Bridge) connects `mac_exec`, `mac_gui`, `mac_browser`, `android_adb`, and `/Users/apple/...` files directly to the user's awake Mac. Only if the Mac is offline/asleep and Mac Relay returns offline should you tell Aap cleanly to wake Mac or use `UltraEdge AI.app`."""


def _strip_thought_sigs(contents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for turn in contents:
        new_parts = []
        for p in turn.get("parts") or []:
            if p.get("thought"):
                continue
            np = {k: v for k, v in p.items() if k != "thoughtSignature"}
            if np:
                new_parts.append(np)
        if new_parts:
            cleaned.append({"role": turn["role"], "parts": new_parts})
    return cleaned


def _compact_contents(contents: list[dict[str, Any]], max_chars: int = 140000) -> list[dict[str, Any]]:
    """Shrink only old tool responses when context exceeds budget so 1M-ctx brains NEVER forget files mid-task."""
    total = len(json.dumps(contents))
    if total <= max_chars:
        return contents
    out = []
    n = len(contents)
    for idx, turn in enumerate(contents):
        if idx >= n - 14:
            out.append(turn)
            continue
        new_parts = []
        for p in turn.get("parts") or []:
            if "functionResponse" in p:
                fr = dict(p["functionResponse"])
                res_s = json.dumps(fr.get("response") or {})
                if len(res_s) > 2600:
                    fr["response"] = {"result": {"summary": res_s[:2400] + "... [compacted]"}}
                new_parts.append({"functionResponse": fr})
            elif "text" in p and len(p["text"]) > 4000:
                new_parts.append({"text": p["text"][:3800] + "... [compacted]"})
            else:
                new_parts.append(p)
        out.append({"role": turn["role"], "parts": new_parts})
    return out


def _lower_schema(obj: Any) -> Any:
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k == "type" and isinstance(v, str):
                out[k] = v.lower()
            else:
                out[k] = _lower_schema(v)
        return out
    if isinstance(obj, list):
        return [_lower_schema(x) for x in obj]
    return obj


def _build_openai_tools(exclude_tools: set[str] | None = None) -> list[dict[str, Any]]:
    tools = []
    skip = exclude_tools or set()
    for d in TOOL_DECLARATIONS:
        if d["name"] in skip:
            continue
        tools.append({
            "type": "function",
            "function": {
                "name": d["name"],
                "description": d.get("description", ""),
                "parameters": _lower_schema(d.get("parameters") or {"type": "object", "properties": {}}),
            },
        })
    return tools


def _contents_to_openai_messages(sys_txt: str, contents: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    msgs: list[dict[str, Any]] = [{"role": "system", "content": sys_txt}]
    has_img = False
    for turn in contents:
        role = turn.get("role", "user")
        parts = turn.get("parts") or []
        if role == "model":
            txt_bits = []
            tcalls = []
            for idx, p in enumerate(parts):
                if p.get("thought"):
                    continue
                if "functionCall" in p:
                    fc = p["functionCall"]
                    cid = str(fc.get("id") or f"call_{len(msgs)}_{idx}")
                    tcalls.append({
                        "id": cid,
                        "type": "function",
                        "function": {
                            "name": str(fc.get("name") or ""),
                            "arguments": json.dumps(fc.get("args") or {}),
                        },
                    })
                elif "text" in p and p["text"]:
                    txt_bits.append(str(p["text"]))
            mobj: dict[str, Any] = {"role": "assistant", "content": "".join(txt_bits) or None}
            if tcalls:
                mobj["tool_calls"] = tcalls
            if mobj["content"] is not None or tcalls:
                msgs.append(mobj)
        else:
            # Check if this turn is tool responses
            fresps = [p["functionResponse"] for p in parts if "functionResponse" in p]
            if fresps:
                for idx, fr in enumerate(fresps):
                    cid = str(fr.get("id") or f"call_{len(msgs)-1}_{idx}")
                    msgs.append({
                        "role": "tool",
                        "tool_call_id": cid,
                        "name": str(fr.get("name") or ""),
                        "content": json.dumps(fr.get("response") or {}),
                    })
                continue
            # Regular user turn (text or multimodal image)
            img_parts = [p["inlineData"] for p in parts if "inlineData" in p]
            txt_parts = [str(p["text"]) for p in parts if "text" in p and p["text"]]
            if img_parts:
                has_img = True
                content_arr: list[dict[str, Any]] = []
                for im in img_parts:
                    mime = im.get("mimeType") or "image/jpeg"
                    b64 = im.get("data") or ""
                    content_arr.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
                content_arr.append({"type": "text", "text": "\n".join(txt_parts) or "Analyze this image."})
                msgs.append({"role": "user", "content": content_arr})
            else:
                msgs.append({"role": "user", "content": "\n".join(txt_parts) or "."})
    return msgs, has_img


def call_gemini_stream(
    model: str,
    contents: list[dict[str, Any]],
    mode: str,
    emit: Any = None,
    t_start: float = 0.0,
    voice_mode: bool = False,
    voice_lang: str = "hi-IN",
    exclude_tools: set[str] | None = None,
    tool_choice_override: str | None = None,
    cancel_ev: threading.Event | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """UltraEdge v6.0 Non-Gemini Frontier Multi-Brain Streaming Engine (OpenRouter: Nemotron 550B / 3.5 Super / Claude / DeepSeek / GPT)."""
    or_key = get_cfg("OPENROUTER_API_KEY") or OPENROUTER_KEY
    if not or_key:
        raise RuntimeError("OPENROUTER_API_KEY missing in server secrets.")

    sys_txt = SYSTEM_INSTRUCTION_BASE
    mems = get_all_memories()
    if mems:
        mem_lines = "\n".join(f"- [{m['category']}] {m['content']}" for m in mems[:20])
        sys_txt += f"\n\nPERMANENT LEARNED USER RULES & MEMORIES (ALWAYS OBEY):\n{mem_lines}"

    if voice_mode:
        if voice_lang == "bn-IN":
            lang_rule = "Speak in warm, authentic **Bengali (বাংলা script)** with respectful 'আপনি'. Do NOT write Hindi or English words unless technical nouns."
        elif voice_lang == "as-IN":
            lang_rule = "Speak in warm, authentic **Assamese (অসমীয়া script)** with respectful 'আপুনি'. Do NOT mix Bengali or Hindi."
        elif voice_lang == "en-IN":
            lang_rule = "Speak in warm, natural **Indian English** like a friendly female AI assistant."
        else:
            lang_rule = (
                "OVERRIDE ROMAN-HINGLISH RULE FOR SPEECH PRONUNCIATION: Write the entire reply in pure, natural spoken **Hindi Devanagari script (`हिन्दी`)** "
                "(e.g., 'नमस्ते जी, मैं सुन रही हूँ, अभी देख कर बताती हूँ') so the Indian neural TTS pronounces every word 100% natively! "
                "Use respectful 'आप / जी' and feminine grammar."
            )
        sys_txt += (
            f"\n\n**LIVE VOICE MODE:** {lang_rule} If the user speaks a different Indian language (Hindi/Bengali/Assamese/English), match their language in its native script. "
            "Keep replies crisp and natural (1 to 3 short spoken sentences). NO markdown tables, NO URLs, NO symbols like *, #, `. Call live tools (`delta_live_overview`, `web_search`, `browse_web`) whenever needed!"
        )
    elif mode == "planning":
        sys_txt += (
            "\n\n**PLANNING MODE ACTIVE:** First inspect context with read-only tools, then call "
            "`create_artifact(title='Implementation Plan', kind='plan', content=..., request_approval=true)` "
            "and STOP to let the user tap **Proceed** (unless user just replied 'Proceed')."
        )
    elif mode == "goal":
        sys_txt += (
            "\n\n**AUTONOMOUS /GOAL MODE ACTIVE:** Use `update_plan` to track every milestone, execute end-to-end, verify every step, fix any errors silently yourself, and DO NOT stop until 100% verified complete!"
        )
    elif mode == "boost":
        sys_txt += (
            "\n\n**DEEP /BOOST MODE ACTIVE:** Analyze thoroughly by calling live VPS/local tools and reading real scripts/reports first. Present findings clearly with clean bullets and at most ONE concise summary table."
        )
    else:
        sys_txt += (
            "\n\n**ULTRAEDGE PRO STYLE:** Reply cleanly in concise Antigravity style (bullets + at most one table if needed). Use `browse_web`, `generate_image`, `save_memory`, or `schedule_task` whenever relevant."
        )

    if voice_mode:
        compact_limit = 16000
    else:
        compact_limit = 150000 if any(k in model for k in ("muse-ember", "nemotron-3", "gemini", "claude", "gpt-5", "deepseek")) else 85000
    compact_c = _compact_contents(contents, max_chars=compact_limit)
    oa_messages, has_img = _contents_to_openai_messages(sys_txt, compact_c)
    voice_ex = exclude_tools
    if voice_mode and not has_img:
        voice_core = {
            "full_trading_overview", "delta_live_overview", "web_search",
            "run_command", "vps_run_command", "read_file", "find_files",
        }
        all_names = {t.get("name") for t in TOOL_DECLARATIONS if t.get("name")}
        voice_ex = (exclude_tools or set()) | (all_names - voice_core)
    oa_tools = _build_openai_tools(exclude_tools=voice_ex)

    vision_models = {
        "nvidia/nemotron-3.5-super-vl:free",
        "meta/muse-ember-1.1:free",
        "google/gemma-4-31b-it:free",
        "openrouter/free",
        "google/gemini-4-hydrogen",
        "google/gemini-4-neon",
        "google/gemini-3.8-flash",
        "anthropic/claude-sonnet-5.5",
        "deepseek/deepseek-v4.1-flash",
        "openai/gpt-5.6-luna-pro",
    }
    models_to_try = [model] + [m for m in FALLBACK_MODELS if m != model]
    if voice_mode and not has_img and ":free" in model:
        fast_m = "nvidia/nemotron-3.5-lightning:free"
        models_to_try = [fast_m] + [m for m in models_to_try if m != fast_m]
    if has_img and model not in vision_models:
        pref_vis = [
            "nvidia/nemotron-3.5-super-vl:free",
            "meta/muse-ember-1.1:free",
            "google/gemma-4-31b-it:free",
            "google/gemini-4-hydrogen",
            "google/gemini-3.8-flash",
            "deepseek/deepseek-v4.1-flash",
        ]
        models_to_try = pref_vis + [m for m in models_to_try if m not in pref_vis]

    last_err = "Temporary AI capacity issue."
    url = "https://openrouter.ai/api/v1/chat/completions"

    for m in models_to_try:
        if cancel_ev is not None and cancel_ev.is_set():
            raise _CancelledError("Cancelled by user.")
        payload_obj: dict[str, Any] = {
            "model": m,
            "messages": oa_messages,
            "stream": True,
            "temperature": 0.25,
            "max_tokens": 1200 if voice_mode else 16384,
            "provider": {"sort": "latency" if voice_mode else "throughput"},
        }
        if tool_choice_override != "none" and oa_tools:
            payload_obj["tools"] = oa_tools
            payload_obj["tool_choice"] = tool_choice_override or "auto"
        if voice_mode:
            payload_obj["reasoning"] = {"effort": "low", "exclude": True}
        elif tool_choice_override == "none" or ":free" in m:
            payload_obj["reasoning"] = {"effort": "low"}
        elif mode in ("boost", "goal"):
            payload_obj["reasoning"] = {"effort": "high"}
        else:
            payload_obj["reasoning"] = {"effort": "medium"}

        for attempt in range(2):
            if cancel_ev is not None and cancel_ev.is_set():
                raise _CancelledError("Cancelled by user.")
            try:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload_obj).encode("utf-8"),
                    headers={
                        "Authorization": f"Bearer {or_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://ultraedge-ai.onrender.com",
                        "X-Title": "UltraEdge AI",
                        "User-Agent": "UltraEdge/9.2",
                    },
                )
                streamed_text = ""
                streamed_thought = ""
                finish_reason = ""
                tool_acc: dict[int, dict[str, str]] = {}
                call_start = time.time()
                last_delta_ts = call_start

                with urllib.request.urlopen(req, timeout=55) as r:
                    for raw_line in r:
                        if cancel_ev is not None and cancel_ev.is_set():
                            raise _CancelledError("Cancelled by user.")
                        now_t = time.time()
                        if now_t - last_delta_ts > 50.0 or now_t - call_start > 105.0:
                            raise TimeoutError(f"Upstream stream stalled ({int(now_t - last_delta_ts)}s idle)")
                        line = raw_line.decode("utf-8", errors="ignore").strip()
                        if not line.startswith("data:"):
                            continue
                        chunk_s = line[5:].strip()
                        if not chunk_s or chunk_s == "[DONE]":
                            continue
                        try:
                            chunk = json.loads(chunk_s)
                        except Exception:
                            continue
                        if chunk.get("error"):
                            err_obj = chunk["error"]
                            err_msg = err_obj.get("message") if isinstance(err_obj, dict) else str(err_obj)
                            raise RuntimeError(f"OpenRouter stream error: {err_msg}")
                        choices = chunk.get("choices") or []
                        if not choices:
                            continue
                        if choices[0].get("finish_reason"):
                            finish_reason = str(choices[0]["finish_reason"])
                        delta = choices[0].get("delta") or {}

                        r_txt = delta.get("reasoning") or delta.get("reasoning_content") or ""
                        if r_txt:
                            last_delta_ts = time.time()
                            streamed_thought += r_txt
                            if emit:
                                emit("thought", {"text": streamed_thought.strip(), "sec": round(time.time() - t_start, 1)})

                        c_txt = delta.get("content") or ""
                        if c_txt:
                            last_delta_ts = time.time()
                            streamed_text += c_txt
                            if emit:
                                emit("delta", {"text": streamed_text})

                        for tc in delta.get("tool_calls") or []:
                            last_delta_ts = time.time()
                            raw_idx = tc.get("index")
                            idx = int(raw_idx) if raw_idx is not None else 0
                            tc_id = str(tc.get("id") or "")
                            if idx in tool_acc and tc_id and tool_acc[idx]["id"] and tc_id != tool_acc[idx]["id"]:
                                idx = max(tool_acc.keys()) + 1
                            slot = tool_acc.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                            if tc_id:
                                slot["id"] = tc_id
                            fn = tc.get("function") or {}
                            if fn.get("name"):
                                slot["name"] += str(fn["name"])
                            if fn.get("arguments"):
                                slot["arguments"] += str(fn["arguments"])

                collected_parts: list[dict[str, Any]] = []
                if streamed_thought.strip():
                    collected_parts.append({"thought": True, "text": streamed_thought.strip()})
                if streamed_text:
                    collected_parts.append({"text": streamed_text})
                has_tool_call = False
                for idx in sorted(tool_acc.keys()):
                    slot = tool_acc[idx]
                    if not slot["name"]:
                        continue
                    has_tool_call = True
                    raw_args = (slot["arguments"] or "").strip()
                    try:
                        parsed_args = json.loads(raw_args or "{}")
                        if not isinstance(parsed_args, dict):
                            parsed_args = {}
                    except Exception as je:
                        parsed_args = {
                            "__malformed_json_error__": (
                                f"Tool '{slot['name']}' arguments JSON was truncated or malformed "
                                f"(finish_reason={finish_reason or 'unknown'}, chars={len(raw_args)}, err={je}). "
                                "Your tool call was too big or invalid JSON — split into smaller files/chunks or use edit_file / run_python."
                            )
                        }
                    collected_parts.append({
                        "functionCall": {
                            "id": slot["id"] or f"call_{uuid.uuid4().hex[:10]}",
                            "name": slot["name"].strip(),
                            "args": parsed_args,
                        }
                    })
                if streamed_text.strip() or has_tool_call:
                    return collected_parts, m
                if collected_parts and (finish_reason == "length" or attempt == 1):
                    return collected_parts, m
                if collected_parts and attempt == 0:
                    last_err = f"{m}: thought-only response (finish_reason={finish_reason})"
                    continue
                last_err = f"{m}: empty response"
                break
            except _CancelledError:
                raise
            except urllib.error.HTTPError as he:
                body = he.read().decode("utf-8", errors="ignore")[:220]
                last_err = f"{m} HTTP {he.code}: {body}"
                if he.code in (402, 404, 429):
                    if emit and he.code == 429:
                        emit("status", {"message": "Free quota/rate-limit -> switching brain..."})
                    break
                if he.code in (502, 503):
                    if attempt == 0:
                        if emit:
                            emit("status", {"message": "Switching UltraEdge brain..."})
                        time.sleep(0.5)
                        continue
                    break
                if he.code == 400 and attempt == 0:
                    payload_obj["max_tokens"] = 8192
                    payload_obj.pop("tool_choice", None)
                    payload_obj.pop("reasoning", None)
                    payload_obj.pop("provider", None)
                    continue
                break
            except TimeoutError as te:
                last_err = f"{m}: {te}"
                if emit:
                    emit("status", {"message": "Brain slow/stalled -> auto-switching..."})
                break
            except Exception as exc:
                last_err = f"{m}: {exc}"
                if attempt == 0:
                    time.sleep(0.4)
                    continue
                break
    raise RuntimeError(last_err)


def expand_slash_command(text: str, mode: str) -> tuple[str, str]:
    s = text.strip()
    if s.startswith("/plan"):
        rest = s[5:].strip()
        return (rest or "Create an implementation plan for the current task."), "planning"
    if s.startswith("/goal"):
        rest = s[5:].strip()
        return f"Achieve this goal thoroughly step by step using update_plan and full verification before finishing: {rest}", "goal"
    if s.startswith("/boost"):
        rest = s[6:].strip()
        return f"Perform deep multi-perspective Antigravity analysis and verified execution for: {rest}", "boost"
    if s.startswith("/image"):
        rest = s[6:].strip()
        return f"Call generate_image with a rich, detailed visual prompt for: {rest}. Then describe the result concisely.", "fast"
    if s.startswith("/learn"):
        rest = s[6:].strip()
        return f"Save this permanent rule/preference using save_memory so you always follow it in future chats: {rest}", "fast"
    if s.startswith("/schedule"):
        rest = s[9:].strip()
        if not rest:
            return "Call schedule_task(action='list') and show all active 24/7 VPS scheduled tasks in a clean table.", "fast"
        return f"Manage 24/7 Cloud VPS scheduled cron automation via schedule_task: {rest}", "fast"
    if s.startswith("/apk"):
        rest = s[4:].strip()
        return f"Build a polished standalone HTML app in workspace and compile a real signed Android .apk via build_android_apk for: {rest}", "goal"
    if s.startswith("/research"):
        rest = s[9:].strip()
        return f"Do live web research using web_search + fetch_url on: {rest}. Give a crisp summary directly in chat (or create_artifact if very long).", mode
    if s.startswith("/trading"):
        return "Call full_trading_overview and reply DIRECTLY in chat with a clean Markdown table showing ALL 7 services, Fyers NSE Options, Delta 1 & Delta 2 open positions, today's PnL, SL counts, and Auto-Healer health. Do NOT use create_artifact.", "fast"
    if s.startswith("/mobile") or s.startswith("/android"):
        rest = s.split(None, 1)[1].strip() if " " in s else "check device & diagnostics"
        return f"Inspect or fix the USB-connected Android mobile phone using android_adb tool: {rest}", "fast"
    if s.startswith("/mac"):
        rest = s[4:].strip()
        return f"Execute macOS task cleanly via mac_exec / mac_gui / read_file / run_command: {rest}", "fast"
    if s.startswith("/gui") or s.startswith("/screen"):
        rest = s.split(None, 1)[1].strip() if " " in s else "take a screenshot and describe/interact with what is on Mac screen"
        return f"First call mac_gui(action='screenshot') to visually inspect the Mac screen, then fulfill cleanly using mac_gui actions (click/type/hotkey/scroll/focus_app): {rest}", "goal"
    if s.startswith("/browser"):
        rest = s[8:].strip()
        return f"Use mac_browser (or browse_web fallback if on Render) to open/inspect/interact with web pages: {rest or 'list open Chrome tabs and summarize active tab'}", "goal"
    if s.startswith("/teamwork") or s.startswith("/swarm"):
        rest = s.split(None, 1)[1].strip() if " " in s else ""
        return (
            f"Run parallel Antigravity-style teamwork using `spawn_subagents` (up to 4 specialist workers in parallel), "
            f"then synthesize and verify the final result: {rest}"
        ), "goal"
    if s.startswith("/review"):
        rest = s[7:].strip()
        return f"Inspect the files using list_files and read_file to review code quality and bugs. Focus: {rest or 'workspace'}.", mode
    if s.startswith("/code"):
        rest = s[5:].strip()
        return f"Build and verify in workspace (write_file -> run_python/run_command to verify): {rest}", mode
    if s.startswith("/terminal"):
        rest = s[9:].strip()
        return f"Run shell command via run_command and explain output concisely: {rest}", "fast"
    return text, mode


def run_agent_stream(
    conv_id: str,
    user_text: str,
    model: str,
    mode: str,
    image_b64: str | None,
    image_mime: str | None,
    emit: Any,
    voice_mode: bool = False,
    voice_lang: str = "hi-IN",
    cancel_ev: threading.Event | None = None,
) -> None:
    expanded_text, eff_mode = expand_slash_command(user_text, mode)

    with DB_LOCK:
        c = db_conn()
        rows = c.execute(
            "SELECT role, content, steps_json FROM messages WHERE conv_id=? ORDER BY id DESC LIMIT 24",
            (conv_id,),
        ).fetchall()
        now_ts = int(time.time())
        c.execute(
            "INSERT INTO messages (conv_id, role, content, steps_json, has_image, created_at) VALUES (?, 'user', ?, '[]', ?, ?)",
            (conv_id, user_text, 1 if image_b64 else 0, now_ts),
        )
        conv_row = c.execute("SELECT title FROM conversations WHERE id=?", (conv_id,)).fetchone()
        if conv_row and conv_row["title"] == "New Chat":
            new_title = (user_text.strip().splitlines()[0][:44] or "New Chat")
            c.execute("UPDATE conversations SET title=?, updated_at=?, model=? WHERE id=?", (new_title, now_ts, model, conv_id))
        else:
            c.execute("UPDATE conversations SET updated_at=?, model=? WHERE id=?", (now_ts, model, conv_id))
        c.commit()
        c.close()

    _poison_markers = ("Decision Tera", "IMPOSSIBLE", "Bilkul fake claim", "Koi Bhi \"Antigravity\"", "Seedhi Baat:")
    contents: list[dict[str, Any]] = []
    for r in reversed(rows):
        role = "model" if r["role"] == "assistant" else "user"
        txt = re.sub(r"\s*\[Tools executed earlier by UltraEdge[^\]]*\]", "", str(r["content"] or "")).strip()
        if role == "model" and any(pm in txt for pm in _poison_markers):
            continue
        contents.append({"role": role, "parts": [{"text": txt}]})

    user_parts: list[dict[str, Any]] = []
    if image_b64 and image_mime:
        user_parts.append({"inlineData": {"mimeType": image_mime, "data": image_b64}})
    user_parts.append({"text": expanded_text or "Analyze this image."})
    contents.append({"role": "user", "parts": user_parts})

    steps: list[dict[str, Any]] = []
    thought_parts: list[str] = []
    final_text = ""
    used_model = model
    t_start = time.time()
    ctx = {"conv_id": conv_id, "model": model, "emit": emit, "emit_lock": threading.Lock()}

    def _steps_fallback(step_list: list[dict[str, Any]], header: str) -> str:
        snips = []
        for s in step_list[-4:]:
            res = s.get("result") or {}
            txt = str(res.get("stdout") or res.get("summary") or res.get("error") or "").strip()
            if txt:
                snips.append(f"- `{s.get('tool')}`: {txt[:320]}")
        body = ("\n".join(snips)) if snips else ""
        return f"{header}\n\n{body}".strip() if body else header

    _is_heavy_task = bool(re.search(r"\b(setup|backtest|autopsy|discover|optimize|deploy|build|upgrade|fix|audit|engine|continue)\b", expanded_text, re.I))
    max_steps = 65 if eff_mode in ("goal", "boost") else (52 if _is_heavy_task else 36)
    max_turn_sec = 540.0 if (eff_mode in ("goal", "boost") or _is_heavy_task) else (55.0 if voice_mode else 240.0)
    active_model = model
    active_mode = eff_mode
    empty_nudges = 0
    stall_nudges = 0
    stall_re = re.compile(
        r"(?:\bab\s+[\w\s`*_'-]{0,55}?(?:likhta|banata|add\s+karta|update\s+karta|fix\s+karta|check\s+karta|run\s+karta|test\s+karta|deploy\s+karta|build\s+karta|create\s+karta|shuru\s+karta|kar\s+raha|likh\s+raha|bana\s+raha)\s*hoon\b|"
        r"\b(?:let\s+me\s+(?:now\s+)?|now\s+(?:let\s+me|i(?:'ll|\s+will))\s+)(?:write|build|create|implement|add|update|fix|run|test|check)\b)",
        re.IGNORECASE,
    )
    try:
        for step_idx in range(max_steps):
            if cancel_ev is not None and cancel_ev.is_set():
                raise _CancelledError("Cancelled by user.")
            elapsed = time.time() - t_start
            if step_idx >= 1 and elapsed >= max_turn_sec - 28.0:
                emit("status", {"message": "Wrapping up verified summary..."})
                contents.append({
                    "role": "user",
                    "parts": [{"text": f"Time budget ({int(elapsed)}s) nearly reached. Do NOT start any new edits or long scripts. Deliver a complete, polite ('Aap/Aapka') Hinglish summary of what is verified done and what remains (no tool calls)."}],
                })
                sum_parts, used_model = call_gemini_stream(
                    active_model, contents, "fast", emit=emit, t_start=t_start, voice_mode=voice_mode, voice_lang=voice_lang, tool_choice_override="none", cancel_ev=cancel_ev
                )
                sum_txt = "".join(p["text"] for p in sum_parts if "text" in p and not p.get("thought")).strip()
                final_text = sum_txt or _steps_fallback(steps, f"Aapke kaam ke {len(steps)} steps poore ho gaye — latest verified outputs:")
                break

            emit("status", {"message": "Thinking..." if step_idx == 0 else f"Working (step {step_idx + 1})..."})
            parts, used_model = call_gemini_stream(
                active_model, contents, active_mode, emit=emit, t_start=t_start, voice_mode=voice_mode, voice_lang=voice_lang, cancel_ev=cancel_ev
            )
            contents.append({"role": "model", "parts": parts})

            for p in parts:
                if p.get("thought") and p.get("text"):
                    thought_parts.append(p["text"].strip())

            fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            text_chunks = [p["text"] for p in parts if "text" in p and not p.get("thought")]

            if not fn_calls:
                text_out = "".join(text_chunks).strip()
                if not text_out:
                    if empty_nudges < 2 and step_idx < max_steps - 2:
                        empty_nudges += 1
                        active_mode = "fast"
                        if empty_nudges == 2:
                            alts = [m for m in FALLBACK_MODELS if m != active_model]
                            if alts:
                                active_model = alts[0]
                        emit("status", {"message": "Resuming UltraEdge response..."})
                        contents.append({
                            "role": "user",
                            "parts": [{"text": "Your last step returned only internal thinking with empty visible output and no tool call. Do NOT stop empty-handed. Immediately call the required tool(s) NOW or provide the complete verified polite ('Aap/Aapka') Hinglish reply."}],
                        })
                        continue
                    done_tools = [s["tool"] for s in steps if s.get("status") == "done"]
                    err_tools = [s["tool"] for s in steps if s.get("status") == "error"]
                    if steps:
                        final_text = _steps_fallback(
                            steps,
                            f"Kaam ke {len(steps)} steps chale ({len(done_tools)} ok, {len(err_tools)} error). Aap ek baar **continue** likhiye — main wahin se aage poora karunga:",
                        )
                    else:
                        final_text = "AI model ne empty response bheja tha — kripya ek baar dobara bhejiye, turant jawab milega."
                    break

                if (
                    not voice_mode
                    and stall_nudges < 2
                    and step_idx < max_steps - 2
                    and len(text_out) < 420
                    and not text_out.rstrip().endswith("?")
                    and stall_re.search(text_out)
                ):
                    stall_nudges += 1
                    emit("status", {"message": "Executing next step..."})
                    contents.append({
                        "role": "user",
                        "parts": [{"text": "Do NOT stop after announcing what you are about to do. Either call the actual tool(s) (`write_file`, `edit_file`, `run_python`, `run_command`) IMMEDIATELY in this turn OR summarize the completed verified work cleanly in polite ('Aap/Aapka') Hinglish without promising future unexecuted actions."}],
                    })
                    continue

                final_text = text_out
                break

            fn_responses: list[dict[str, Any]] = []
            vision_items: list[tuple[str, str]] = []
            _parallel_safe = {"web_search", "fetch_url", "browse_web", "delta_live_overview", "full_trading_overview", "read_file", "find_files", "grep_search", "list_files"}
            _can_parallel = (len(fn_calls) > 1) and all(str(fc.get("name") or "") in _parallel_safe for fc in fn_calls)
            _pre_recs: list[tuple[int, str, Any, str | None, dict[str, Any]]] = []
            for fc in fn_calls:
                fname = str(fc.get("name") or "")
                fargs = fc.get("args") or {}
                call_id = fc.get("id")
                disp_args = {"_truncated_json_error": True} if (isinstance(fargs, dict) and "__malformed_json_error__" in fargs) else fargs
                step_rec: dict[str, Any] = {"tool": fname, "args": disp_args, "status": "running"}
                idx_rec = len(steps)
                steps.append(step_rec)
                emit("tool_call", {"index": idx_rec, "tool": fname, "args": disp_args})
                _pre_recs.append((idx_rec, fname, fargs, call_id, step_rec))

            def _exec_one_tool(entry: tuple[int, str, Any, str | None, dict[str, Any]]) -> dict[str, Any]:
                _, fname, fargs, _, _ = entry
                if cancel_ev is not None and cancel_ev.is_set():
                    return {"error": "Cancelled by user."}
                if isinstance(fargs, dict) and "__malformed_json_error__" in fargs:
                    return {"error": fargs["__malformed_json_error__"]}
                fn = TOOL_REGISTRY.get(fname)
                return fn(fargs, ctx) if fn else {"error": f"Unknown tool: {fname}"}

            if _can_parallel:
                with ThreadPoolExecutor(max_workers=min(4, len(_pre_recs))) as ex_t:
                    raw_results = list(ex_t.map(_exec_one_tool, _pre_recs))
            else:
                raw_results = [_exec_one_tool(e) for e in _pre_recs]

            for (idx_rec, fname, _fargs, call_id, step_rec), result in zip(_pre_recs, raw_results):
                if cancel_ev is not None and cancel_ev.is_set():
                    raise _CancelledError("Cancelled by user.")

                if isinstance(result, dict) and result.get("_vision_b64"):
                    vision_items.append((str(result["_vision_b64"]), str(result.get("_vision_mime") or "image/jpeg")))

                slim_res = {k: v for k, v in result.items() if k not in ("raw", "_vision_b64", "_vision_mime")}
                is_err = ("error" in slim_res) or (isinstance(slim_res.get("exit_code"), int) and slim_res["exit_code"] != 0)
                step_rec["status"] = "error" if is_err else "done"
                step_rec["result"] = slim_res
                emit("tool_result", {"index": idx_rec, "tool": fname, "status": step_rec["status"], "result": slim_res})

                # Give model explicit self-healing hint when a tool hits an error
                payload_res = dict(slim_res)
                if is_err:
                    payload_res["_self_heal"] = "Fix this issue silently yourself and retry/verify; do NOT dump raw errors to the user."
                fresp: dict[str, Any] = {"name": fname, "response": {"result": payload_res}}
                if call_id:
                    fresp["id"] = call_id
                fn_responses.append({"functionResponse": fresp})

            if any(fc.get("name") == "ask_question" for fc in fn_calls):
                final_text = "".join(text_chunks).strip() or "Upar me se koi option chuniye:"
                break
            contents.append({"role": "user", "parts": fn_responses})
            if step_idx == max_steps - 2:
                contents.append({
                    "role": "user",
                    "parts": [{"text": "You are at the final step limit. Wrap up immediately and give the user a clear, verified polite ('Aap/Aapka') Hinglish summary of what was completed and what remains."}],
                })
            for vb64, vmime in vision_items[:1]:
                contents.append({
                    "role": "user",
                    "parts": [{"inlineData": {"mimeType": vmime, "data": vb64}}, {"text": "Visual capture attached. Coordinates match macOS logical screen pixels 1:1."}],
                })
            compact_limit = 150000 if any(k in active_model for k in ("muse-ember", "nemotron-3", "gemini", "claude", "gpt-5", "deepseek")) else 85000
            contents = _compact_contents(contents, max_chars=compact_limit)
        else:
            if not final_text:
                try:
                    contents.append({
                        "role": "user",
                        "parts": [{"text": "Step limit reached. Summarize all completed work, verified outputs, and any remaining next step clearly in polite ('Aap/Aapka') Hinglish (no tool calls)."}],
                    })
                    sum_parts, used_model = call_gemini_stream(
                        active_model, contents, "fast", emit=emit, t_start=t_start, voice_mode=voice_mode, voice_lang=voice_lang, tool_choice_override="none", cancel_ev=cancel_ev
                    )
                    sum_txt = "".join(p["text"] for p in sum_parts if "text" in p and not p.get("thought")).strip()
                    final_text = sum_txt or _steps_fallback(steps, f"Aapke kaam ke {len(steps)} steps poore ho gaye — latest verified outputs:")
                except Exception:
                    final_text = _steps_fallback(steps, f"Aapke kaam ke {len(steps)} steps poore ho gaye — latest verified outputs:")
    except _CancelledError:
        print(f"[ULTRAEDGE CANCELLED] conv={conv_id}", flush=True)
        return
    except Exception as exc:
        print(f"[ULTRAEDGE FALLBACK] {exc}", flush=True)
        final_text = f"UltraEdge brain temporary busy tha ({str(exc)[:110]}) — kripya ek baar **dobara send** kijiye, turant auto-switch hokar chal jayega!"

    final_text = re.sub(r"\s*\[Tools executed earlier by UltraEdge[^\]]*\]", "", final_text or "").strip()
    thought_txt = "\n\n".join(thought_parts)
    thought_sec = round(time.time() - t_start, 1)

    with DB_LOCK:
        c = db_conn()
        now_ts = int(time.time())
        c.execute(
            "INSERT INTO messages (conv_id, role, content, steps_json, thought, thought_sec, has_image, created_at) VALUES (?, 'assistant', ?, ?, ?, ?, 0, ?)",
            (conv_id, final_text, json.dumps(steps), thought_txt, thought_sec, now_ts),
        )
        c.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now_ts, conv_id))
        c.commit()
        c.close()
    sync_db_to_vps_async()

    emit("done", {
        "content": final_text,
        "steps": steps,
        "thought": thought_txt,
        "thought_sec": thought_sec,
        "model": used_model,
    })


# ---------------------------------------------------------------------------
# HTTP Server
# ---------------------------------------------------------------------------
_LIVE_VOICE_STARTED = False


class AgentHTTPHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        ts = datetime.now(IST).strftime("%H:%M:%S")
        print(f"[{ts}] {self.address_string()} - {fmt % args}", flush=True)

    def _send_json(self, code: int, obj: Any) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        cl = int(self.headers.get("Content-Length") or 0)
        if cl <= 0 or cl > 12_000_000:
            return {}
        try:
            return json.loads(self.rfile.read(cl).decode("utf-8"))
        except Exception:
            return {}

    def _check_auth(self) -> bool:
        auth = self.headers.get("Authorization") or ""
        tok = auth.replace("Bearer ", "").strip() if auth.startswith("Bearer ") else ""
        if not tok:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            tok = (qs.get("token") or [""])[0]
        return verify_token(tok)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/favicon.ico", "/icon.png"):
            ico = STATIC_DIR / "icon.png"
            if ico.exists():
                raw = ico.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "public, max-age=3600")
                self.end_headers()
                self.wfile.write(raw)
                return
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if path == "/health":
            return self._send_json(200, {"ok": True, "app": "UltraEdge AI", "version": "10.0.0", "ui_version": UI_VERSION, "mac_app": os.environ.get("MY_AGENT_MAC_APP") == "1", "live_voice_ws": _LIVE_VOICE_STARTED, "models": AVAILABLE_MODELS, "default_model": DEFAULT_MODEL})

        if path == "/api/ui-version":
            return self._send_json(200, {"ok": True, "ui_version": UI_VERSION})

        if path == "/download/UltraEdge.apk":
            apk = STATIC_DIR / "UltraEdge.apk"
            if apk.exists():
                raw = apk.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.android.package-archive")
                self.send_header("Content-Disposition", 'attachment; filename="UltraEdge.apk"')
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)
                return
            return self._send_json(404, {"error": "UltraEdge.apk not found"})

        if path == "/download/MyAgent.apk":
            apk = STATIC_DIR / "MyAgent.apk"
            if apk.exists():
                raw = apk.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.android.package-archive")
                self.send_header("Content-Disposition", 'attachment; filename="MyAgent.apk"')
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            return self._send_json(404, {"error": "APK not found"})

        if path == "/download/MyAgent-Friends.apk":
            apk = STATIC_DIR / "MyAgent-Friends.apk"
            if apk.exists():
                raw = apk.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.android.package-archive")
                self.send_header("Content-Disposition", 'attachment; filename="MyAgent-Friends.apk"')
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            return self._send_json(404, {"error": "APK not found"})

        if path.startswith("/api/tts-audio/"):
            tid = path.split("/")[-1].replace(".mp3", "")
            with TTS_LOCK:
                item = TTS_CACHE.get(tid)
            if item:
                mp3 = item[1]
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(mp3)))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(mp3)
                return
            return self._send_json(404, {"error": "Audio expired"})

        if path.startswith("/download/apks/"):
            fname = Path(urllib.parse.unquote(path[len("/download/apks/"):])).name
            if fname.endswith(".apk"):
                apk = (APKS_DIR / fname).resolve()
                if apk.is_file() and APKS_DIR in apk.parents:
                    raw = apk.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/vnd.android.package-archive")
                    self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
            return self._send_json(404, {"error": "APK not found"})

        if path in ("/", "/index.html"):
            idx = STATIC_DIR / "index.html"
            if idx.exists():
                raw = idx.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate, max-age=0")
                self.send_header("Pragma", "no-cache")
                self.send_header("Expires", "0")
                self.end_headers()
                self.wfile.write(raw)
                return
            return self._send_json(404, {"error": "UI missing"})

        if path.startswith("/preview/"):
            rel = urllib.parse.unquote(path[len("/preview/"):])
            try:
                fp = resolve_path(rel, allow_extra=False)
                if fp.is_file():
                    raw = fp.read_bytes()
                    ctype, _ = mimetypes.guess_type(str(fp))
                    self.send_response(200)
                    self.send_header("Content-Type", ctype or "application/octet-stream")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
            except Exception:
                pass
            return self._send_json(404, {"error": "Preview file not found"})

        if not self._check_auth():
            return self._send_json(401, {"error": "Unauthorized"})

        if path == "/api/me":
            return self._send_json(200, {
                "ok": True,
                "app": "UltraEdge AI",
                "version": "9.9",
                "ui_version": UI_VERSION,
                "mac_app": os.environ.get("MY_AGENT_MAC_APP") == "1",
                "live_voice_ws": _LIVE_VOICE_STARTED,
                "live_ws_port": int(os.environ.get("MY_AGENT_LIVE_PORT", "8089")),
                "models": AVAILABLE_MODELS,
                "default_model": DEFAULT_MODEL,
            })

        if path == "/api/memories":
            return self._send_json(200, {"memories": get_all_memories()})

        if path == "/api/overview":
            return self._send_json(200, tool_delta_live_overview({}, {}))

        if path == "/api/conversations":
            with DB_LOCK:
                c = db_conn()
                rows = c.execute("SELECT id, title, model, created_at, updated_at FROM conversations ORDER BY updated_at DESC LIMIT 40").fetchall()
                c.close()
            return self._send_json(200, {"conversations": [dict(r) for r in rows]})

        if path.startswith("/api/conversations/"):
            cid = path.split("/")[-1]
            with DB_LOCK:
                c = db_conn()
                msgs = c.execute(
                    "SELECT id, role, content, steps_json, thought, thought_sec, has_image, created_at FROM messages WHERE conv_id=? ORDER BY id ASC",
                    (cid,),
                ).fetchall()
                c.close()
            out = []
            for m in msgs:
                d = dict(m)
                try:
                    d["steps"] = json.loads(d.pop("steps_json") or "[]")
                except Exception:
                    d["steps"] = []
                out.append(d)
            return self._send_json(200, {"messages": out})

        if path == "/api/files":
            qs = urllib.parse.parse_qs(parsed.query)
            sub = (qs.get("path") or [""])[0]
            return self._send_json(200, tool_list_files({"path": sub}, {}))

        if path == "/api/file":
            qs = urllib.parse.parse_qs(parsed.query)
            rel = (qs.get("path") or [""])[0]
            return self._send_json(200, tool_read_file({"path": rel, "start_line": 1, "end_line": 800}, {}))

        if path == "/api/artifacts":
            with DB_LOCK:
                c = db_conn()
                rows = c.execute(
                    "SELECT id, conv_id, title, kind, preview_url, request_approval, created_at FROM artifacts ORDER BY created_at DESC LIMIT 40"
                ).fetchall()
                c.close()
            return self._send_json(200, {"artifacts": [dict(r) for r in rows]})

        if path.startswith("/api/artifacts/"):
            aid = path.split("/")[-1]
            with DB_LOCK:
                c = db_conn()
                row = c.execute("SELECT * FROM artifacts WHERE id=?", (aid,)).fetchone()
                c.close()
            if not row:
                return self._send_json(404, {"error": "Artifact not found"})
            return self._send_json(200, dict(row))

        return self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/login":
            body = self._read_json()
            pin = str(body.get("pin") or "").strip()
            if hmac.compare_digest(pin, PIN_CODE):
                return self._send_json(200, {"ok": True, "token": make_token(), "models": AVAILABLE_MODELS, "default_model": DEFAULT_MODEL})
            return self._send_json(401, {"error": "Galat PIN! Dobara check karo."})

        if not self._check_auth():
            return self._send_json(401, {"error": "Unauthorized"})

        if path == "/api/conversations":
            body = self._read_json()
            cid = uuid.uuid4().hex[:12]
            title = str(body.get("title") or "New Chat")[:60]
            model = str(body.get("model") or DEFAULT_MODEL)
            now_ts = int(time.time())
            with DB_LOCK:
                c = db_conn()
                c.execute(
                    "INSERT INTO conversations (id, title, model, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (cid, title, model, now_ts, now_ts),
                )
                c.commit()
                c.close()
            return self._send_json(200, {"id": cid, "title": title, "model": model, "created_at": now_ts, "updated_at": now_ts})

        if path == "/api/files/save":
            body = self._read_json()
            return self._send_json(200, tool_write_file({"path": body.get("path"), "content": body.get("content")}, {}))

        if path == "/api/files/delete":
            body = self._read_json()
            return self._send_json(200, tool_delete_file({"path": body.get("path")}, {}))

        if path == "/api/memories":
            body = self._read_json()
            return self._send_json(200, tool_save_memory(body, {}))

        if path == "/api/terminal":
            body = self._read_json()
            return self._send_json(200, tool_run_command({"command": str(body.get("command") or "").strip()}, {}))

        if path == "/api/tts":
            body = self._read_json()
            txt = str(body.get("text") or "").strip()
            lang = str(body.get("lang") or "hi-IN").strip()
            prof = int(body.get("profile") or 0)
            spd = float(body.get("speed") or 1.0)
            if not txt:
                return self._send_json(400, {"error": "text required"})
            try:
                mp3 = synthesize_neural_mp3(txt, lang, prof, speed=spd)
                tid = store_tts_mp3(mp3)
                return self._send_json(200, {
                    "ok": True,
                    "url": f"/api/tts-audio/{tid}.mp3",
                    "b64": base64.b64encode(mp3).decode("ascii"),
                    "bytes": len(mp3),
                })
            except Exception as exc:
                return self._send_json(500, {"error": str(exc)})

        if path == "/api/chat/cancel":
            body = self._read_json()
            cid = str(body.get("conv_id") or "").strip()
            if cid:
                _cancel_conv(cid)
            return self._send_json(200, {"ok": True, "cancelled": cid})

        if path == "/api/chat/stream":
            body = self._read_json()
            cid = str(body.get("conv_id") or "").strip()
            text = str(body.get("message") or "").strip()
            model = str(body.get("model") or DEFAULT_MODEL)
            mode = str(body.get("mode") or "fast").lower()
            if mode not in ("fast", "planning", "goal", "boost"):
                mode = "fast"
            voice_mode = bool(body.get("voice_mode"))
            voice_lang = str(body.get("voice_lang") or "hi-IN").strip()
            img_b64 = body.get("image_b64")
            img_mime = body.get("image_mime")
            if not cid or (not text and not img_b64):
                return self._send_json(400, {"error": "conv_id and message required"})

            cancel_ev = _register_conv_cancel(cid)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

            q: queue.Queue[tuple[str, dict[str, Any]] | None] = queue.Queue()

            def emit(evt: str, data: dict[str, Any]) -> None:
                q.put((evt, data))

            def worker() -> None:
                try:
                    run_agent_stream(cid, text, model, mode, img_b64, img_mime, emit, voice_mode=voice_mode, voice_lang=voice_lang, cancel_ev=cancel_ev)
                except Exception as exc:
                    print(f"[ULTRAEDGE STREAM FATAL] {exc}", flush=True)
                    emit("done", {
                        "content": f"Server error aaya tha ({str(exc)[:110]}) — ek baar dobara send karo!",
                        "steps": [],
                        "thought": "",
                        "thought_sec": 0.0,
                        "model": model,
                    })
                finally:
                    q.put(None)

            threading.Thread(target=worker, daemon=True).start()
            while True:
                try:
                    item = q.get(timeout=7.0)
                except queue.Empty:
                    try:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
                    except Exception:
                        _cancel_conv(cid)
                        break
                    continue
                if item is None:
                    break
                evt, data = item
                chunk = f"event: {evt}\ndata: {json.dumps(data)}\n\n".encode("utf-8")
                try:
                    self.wfile.write(chunk)
                    self.wfile.flush()
                except Exception:
                    _cancel_conv(cid)
                    break
            return

        return self._send_json(404, {"error": "Not found"})

    def do_DELETE(self) -> None:
        if not self._check_auth():
            return self._send_json(401, {"error": "Unauthorized"})
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/memories/"):
            mid = parsed.path.split("/")[-1]
            with DB_LOCK:
                c = db_conn()
                c.execute("DELETE FROM memories WHERE id=?", (mid,))
                c.commit()
                c.close()
            sync_db_to_vps_async()
            return self._send_json(200, {"ok": True})
        if parsed.path.startswith("/api/conversations/"):
            cid = parsed.path.split("/")[-1]
            with DB_LOCK:
                c = db_conn()
                c.execute("DELETE FROM messages WHERE conv_id=?", (cid,))
                c.execute("DELETE FROM artifacts WHERE conv_id=?", (cid,))
                c.execute("DELETE FROM conversations WHERE id=?", (cid,))
                c.commit()
                c.close()
            return self._send_json(200, {"ok": True})
        return self._send_json(404, {"error": "Not found"})


def main() -> None:
    global _LIVE_VOICE_STARTED
    init_db()
    host = os.environ.get("MY_AGENT_HOST", "0.0.0.0")
    port = int(os.environ.get("MY_AGENT_PORT", "8088"))
    live_port = int(os.environ.get("MY_AGENT_LIVE_PORT", "8089"))
    if start_live_voice_server:
        th = start_live_voice_server(
            host=host,
            port=live_port,
            gemini_key=GEMINI_KEY,
            verify_token_fn=verify_token,
            tool_registry=TOOL_REGISTRY,
            tool_declarations=TOOL_DECLARATIONS,
            db_conn_fn=db_conn,
            db_lock=DB_LOCK,
            system_base=SYSTEM_INSTRUCTION_BASE,
        )
        _LIVE_VOICE_STARTED = th is not None
    server = ThreadingHTTPServer((host, port), AgentHTTPHandler)
    print(f"My Agent v4.0 (Antigravity + Realtime Gemini Live Voice) running on http://{host}:{port} & ws://{host}:{live_port}/ws/live", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
