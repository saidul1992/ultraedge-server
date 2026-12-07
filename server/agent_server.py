#!/usr/bin/env python3
"""
My Agent v3.0 — Exact Google Antigravity Experience on Android.
Pure Python 3 stdlib (~24 MB RAM) running 24/7 on Cloud VPS (cloud-server:8088).

Upgrades in v3.0:
  - Exact Antigravity System Prompt + User's Trading Rules (#1-#10) & Direct-Answer Discipline
    (Answers crisp & direct in chat with Markdown tables; uses Artifacts only for plans/long reports/apps)
  - Real Live `delta_live_overview`: fetches live Delta Exchange wallet balances, open positions,
    live mark prices/unrealized PnL, today's trades/SLs, AND latest AI scan logs for Delta 1 & Delta 2!
  - Full safe `run_command` + codebase access to workspace AND `/root/delta-exchange-mcp` & `/root/delta-account-2`
  - 5-model reliable free-tier Gemini fallback chain (`gemini-flash-lite-latest`, `gemini-3.5-flash-lite`,
    `gemini-3.5-flash`, `gemini-3-flash-preview`, `gemini-flash-latest`)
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
import sqlite3
import subprocess
import sys
import threading
import time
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
WORKSPACE_DIR = Path(os.environ.get("MY_AGENT_WORKSPACE", str(APP_DIR / "workspace"))).resolve()
DB_PATH = Path(os.environ.get("MY_AGENT_DB", str(APP_DIR / "my_agent.db"))).resolve()

ALLOWED_EXTRA_ROOTS = [
    Path("/root/delta-exchange-mcp").resolve(),
    Path("/root/delta-account-2").resolve(),
]

AVAILABLE_MODELS = [
    {"id": "nvidia/nemotron-3-ultra-550b-a55b:free", "label": "UltraEdge 550B (Free)"},
    {"id": "nvidia/nemotron-3.5-super-vl:free", "label": "UltraEdge Vision 1M (Free)"},
    {"id": "nvidia/nemotron-3.5-lightning:free", "label": "UltraEdge Fast 1M (Free)"},
    {"id": "openrouter/free", "label": "UltraEdge Auto (Free)"},
    {"id": "anthropic/claude-sonnet-4", "label": "Claude Sonnet 4 (Pro)"},
    {"id": "deepseek/deepseek-r1", "label": "DeepSeek R1 (Pro)"},
    {"id": "openai/gpt-4.1", "label": "GPT-4.1 (Pro)"},
]
DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
FALLBACK_MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "nvidia/nemotron-3.5-lightning:free",
    "openrouter/free",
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
    APP_DIR / ".env",
    Path("/root/my-agent/.env"),
    Path("/root/delta-exchange-mcp/.env"),
    Path("/Users/apple/.gemini/antigravity/scratch/delta-exchange-mcp/.env"),
])


def get_cfg(key: str, default: str = "") -> str:
    return os.environ.get(key) or ENV_MAP.get(key) or default


PIN_CODE = get_cfg("MY_AGENT_PIN", "__SET_MY_AGENT_PIN_SECRET__")
AUTH_SECRET = get_cfg("MY_AGENT_SECRET", hashlib.sha256((PIN_CODE + "_ultraedge_v6_salt").encode()).hexdigest())
GEMINI_KEY = get_cfg("GEMINI_API_KEY", "")
OPENROUTER_KEY = get_cfg("OPENROUTER_API_KEY", "")
GITHUB_TOKEN = get_cfg("GITHUB_TOKEN", "")
APKS_DIR = (STATIC_DIR / "apks").resolve()

WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
APKS_DIR.mkdir(parents=True, exist_ok=True)
DB_LOCK = threading.Lock()

try:
    import edge_tts  # type: ignore
except Exception:
    edge_tts = None

TTS_CACHE: dict[str, tuple[float, bytes]] = {}
TTS_LOCK = threading.Lock()


def store_tts_mp3(mp3: bytes) -> str:
    tid = uuid.uuid4().hex[:12]
    now = time.time()
    with TTS_LOCK:
        for k in [k for k, (ts, _) in TTS_CACHE.items() if now - ts > 120]:
            TTS_CACHE.pop(k, None)
        TTS_CACHE[tid] = (now, mp3)
    return tid


def synthesize_neural_mp3(text: str, lang: str = "hi-IN", profile: int = 0) -> bytes:
    """Synthesize warm ChatGPT-style female neural voice MP3 via edge-tts (~1.2s)."""
    if not edge_tts:
        raise RuntimeError("edge_tts not installed")
    clean = re.sub(r"[#*_`~|>\[\]]+", " ", text or "")
    clean = re.sub(r"\s+", " ", clean).strip()[:850]
    if not clean:
        return b""

    if lang == "as-IN":
        voice = "bn-IN-TanishaaNeural"  # Warm female neural voice for Eastern Nagari (Assamese) script
    elif lang == "en-IN":
        voice = "en-IN-NeerjaNeural"
    else:
        voice = "hi-IN-SwaraNeural"

    if profile == 1:  # Soft Female
        rate, pitch = "-4%", "+4Hz"
    elif profile == 2:  # Crisp Female
        rate, pitch = "+9%", "+2Hz"
    else:  # Warm ChatGPT Female
        rate, pitch = "+3%", "+1Hz"

    async def _gen() -> bytes:
        comm = edge_tts.Communicate(clean, voice, rate=rate, pitch=pitch)
        buf = bytearray()
        async for ch in comm.stream():
            if ch.get("type") == "audio":
                buf.extend(ch["data"])
        return bytes(buf)

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_gen())
    finally:
        loop.close()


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
    if allow_extra and raw.startswith("/"):
        target = Path(raw).resolve()
        for root in [WORKSPACE_DIR] + ALLOWED_EXTRA_ROOTS:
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
    return s.startswith("/root/delta-exchange-mcp") or s.startswith("/root/delta-account-2")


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


# ---------------------------------------------------------------------------
# Real Antigravity Agent Tools
# ---------------------------------------------------------------------------
def tool_list_files(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    sub = str(args.get("path") or "").strip()
    if _is_vps_path(sub):
        res = _vps_bridge_call("POST", "/bridge/file/list", {"path": sub})
        if res is not None:
            return res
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
    end_l = int(args.get("end_line") or (start_l + 250))
    if _is_vps_path(rel):
        res = _vps_bridge_call("POST", "/bridge/file/read", {"path": rel, "start_line": start_l, "end_line": end_l})
        if res is not None:
            return res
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
        return {"path": rel, "total_lines": len(lines), "content": numbered[:8500], "raw": raw[:35000]}
    except Exception as exc:
        return {"error": str(exc)}


def tool_write_file(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    rel = str(args.get("path") or "").strip()
    content = str(args.get("content") or "")
    if _is_vps_path(rel):
        res = _vps_bridge_call("POST", "/bridge/file/write", {"path": rel, "content": content})
        if res is not None:
            return res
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


def tool_grep_search(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    pattern = str(args.get("pattern") or "").strip()
    sub = str(args.get("path") or "").strip()
    if not pattern:
        return {"error": "pattern is required"}
    if _is_vps_path(sub):
        res = _vps_bridge_call("POST", "/bridge/file/grep", {"pattern": pattern, "path": sub})
        if res is not None:
            return res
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
    if not code.strip():
        return {"error": "code is required"}
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(WORKSPACE_DIR),
            capture_output=True,
            text=True,
            timeout=30,
        )
        return {"exit_code": proc.returncode, "stdout": (proc.stdout or "")[:9000], "stderr": (proc.stderr or "")[:4000]}
    except subprocess.TimeoutExpired:
        return {"error": "Python execution timed out (30s limit)."}
    except Exception as exc:
        return {"error": str(exc)}


def tool_run_command(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    cmd = str(args.get("command") or "").strip()
    if not cmd:
        return {"error": "command is required"}
    for pat in DANGEROUS_SHELL_PATTERNS:
        if re.search(pat, cmd, re.IGNORECASE):
            return {"error": "Blocked destructive OS command for safety."}
    # If running on Render Cloud with Trading VPS Bridge connected, execute directly on Trading VPS!
    res = _vps_bridge_call("POST", "/bridge/cmd", {"command": cmd}, timeout=35)
    if res is not None:
        return res
    try:
        proc = subprocess.run(
            cmd,
            shell=True,
            cwd=str(WORKSPACE_DIR),
            capture_output=True,
            text=True,
            timeout=30,
        )
        return {"exit_code": proc.returncode, "stdout": (proc.stdout or "")[:9000], "stderr": (proc.stderr or "")[:4000]}
    except subprocess.TimeoutExpired:
        return {"error": "Command timed out (30s limit)."}
    except Exception as exc:
        return {"error": str(exc)}


def tool_web_search(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    query = str(args.get("query") or "").strip()
    if not query:
        return {"error": "query is required"}
    results: list[dict[str, str]] = []
    try:
        q = urllib.parse.urlencode({"q": query})
        req = urllib.request.Request(
            f"https://html.duckduckgo.com/html/?{q}",
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36"},
        )
        with urllib.request.urlopen(req, timeout=12) as r:
            body = r.read().decode("utf-8", errors="ignore")
        links = re.findall(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', body, re.S)
        snips = re.findall(r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>', body, re.S)
        for idx, (href, title) in enumerate(links[:6]):
            clean_t = html.unescape(re.sub(r"<[^>]+>", "", title)).strip()
            clean_s = html.unescape(re.sub(r"<[^>]+>", "", snips[idx])).strip() if idx < len(snips) else ""
            if "uddg=" in href:
                m = re.search(r"uddg=([^&]+)", href)
                if m:
                    href = urllib.parse.unquote(m.group(1))
            results.append({"title": clean_t[:140], "url": href[:240], "snippet": clean_s[:260]})
    except Exception:
        pass
    if not results:
        try:
            q = urllib.parse.quote(query)
            req = urllib.request.Request(
                f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            root = ET.fromstring(urllib.request.urlopen(req, timeout=10).read())
            for item in root.findall(".//item")[:6]:
                results.append({
                    "title": (item.findtext("title") or "").strip()[:140],
                    "url": (item.findtext("link") or "").strip()[:240],
                    "snippet": (item.findtext("pubDate") or "").strip(),
                })
        except Exception as exc:
            return {"error": f"Web search failed: {exc}"}
    return {"query": query, "results": results}


def tool_fetch_url(args: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
    url = str(args.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        return {"error": "URL must start with http:// or https://"}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=12) as r:
            raw = r.read(120000).decode("utf-8", errors="ignore")
        text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        text = re.sub(r"\s+", " ", text).strip()
        return {"url": url, "text": text[:7000]}
    except Exception as exc:
        return {"error": str(exc)}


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
    """Ultra-fast live overview of Delta 1 & Delta 2 (via Trading VPS Bridge on Render, or locally on VPS!)."""
    res = _vps_bridge_call("GET", "/bridge/delta-overview", timeout=10)
    if res is not None and "error" not in res:
        return res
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
        diff_info = build_diff_summary(old_text, new_text, rel)
        return {
            "ok": True,
            "path": rel,
            "commit": (res.get("commit") or {}).get("sha", "")[:8],
            "auto_deploy": "Render auto-deploy triggered — live in ~20 seconds!",
            "added": diff_info["added"],
            "removed": diff_info["removed"],
            "diff": diff_info["diff"],
        }
    except Exception as exc:
        return {"error": f"Self-upgrade failed: {exc}"}


TOOL_REGISTRY = {
    "list_files": tool_list_files,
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
    {"name": "list_files", "description": "List files/folders in workspace or /root/delta-exchange-mcp or /root/delta-account-2.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}}}},
    {"name": "read_file", "description": "Read a file with line numbers (supports workspace relative path or /root/delta-exchange-mcp/... / /root/delta-account-2/...).", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "start_line": {"type": "INTEGER"}, "end_line": {"type": "INTEGER"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Create or overwrite a file (returns unified diff & preview_url for workspace HTML).", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["path", "content"]}},
    {"name": "edit_file", "description": "Exact find & replace edit on a file (returns unified diff).", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "target": {"type": "STRING"}, "replacement": {"type": "STRING"}}, "required": ["path", "target", "replacement"]}},
    {"name": "delete_file", "description": "Delete a file in workspace.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}}, "required": ["path"]}},
    {"name": "grep_search", "description": "Search regex/text pattern across files.", "parameters": {"type": "OBJECT", "properties": {"pattern": {"type": "STRING"}, "path": {"type": "STRING"}}, "required": ["pattern"]}},
    {"name": "run_python", "description": "Run Python 3 script in workspace and return stdout/stderr.", "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}}, "required": ["code"]}},
    {"name": "run_command", "description": "Run a shell/Linux command LIVE on the user's Cloud Trading VPS (check services, logs, run backtests, git, etc.).", "parameters": {"type": "OBJECT", "properties": {"command": {"type": "STRING"}}, "required": ["command"]}},
    {"name": "web_search", "description": "Search live internet for news, prices, docs, or facts.", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "fetch_url", "description": "Fetch readable text from a URL.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "browse_web", "description": "Browse & read modern JavaScript-rendered websites cleanly (extracts live prices, tables, headlines, links, forms).", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "update_plan", "description": "Show live Antigravity task progress checklist (todo/doing/done) for multi-step coding or research tasks.", "parameters": {"type": "OBJECT", "properties": {"title": {"type": "STRING"}, "steps": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"text": {"type": "STRING"}, "status": {"type": "STRING"}}, "required": ["text", "status"]}}}, "required": ["title", "steps"]}},
    {"name": "create_artifact", "description": "Create an Artifact card for implementation plans (kind='plan' with request_approval=true), deep reports (kind='report'), or interactive HTML apps (kind='app'). Do NOT use for quick status replies.", "parameters": {"type": "OBJECT", "properties": {"title": {"type": "STRING"}, "kind": {"type": "STRING"}, "content": {"type": "STRING"}, "request_approval": {"type": "BOOLEAN"}}, "required": ["title", "kind", "content"]}},
    {"name": "delta_live_overview", "description": "Instant live status of Delta 1, Delta 2 & Guardian on VPS: live prices, open positions with live unrealized R, today's trades/PnL/SLs, and recent AI logs.", "parameters": {"type": "OBJECT", "properties": {}}},
    {"name": "build_android_apk", "description": "Compile and sign a REAL Android .apk in the cloud using GitHub Actions. Pass app_name and either html_file_path or html_content or url_override.", "parameters": {"type": "OBJECT", "properties": {"app_name": {"type": "STRING"}, "html_file_path": {"type": "STRING"}, "html_content": {"type": "STRING"}, "url_override": {"type": "STRING"}, "package_id": {"type": "STRING"}, "bg_hex": {"type": "STRING"}}, "required": ["app_name"]}},
    {"name": "check_apk_build", "description": "Check status of a GitHub Actions APK build by tag and fetch direct 1-tap .apk download link.", "parameters": {"type": "OBJECT", "properties": {"tag": {"type": "STRING"}}, "required": ["tag"]}},
    {"name": "generate_image", "description": "Generate a real AI image (logo, icon, poster, art, thumbnail) and display it directly inline in chat.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING"}, "filename": {"type": "STRING"}, "width": {"type": "INTEGER"}, "height": {"type": "INTEGER"}}, "required": ["prompt"]}},
    {"name": "save_memory", "description": "Permanently save a user rule, preference, or learned instruction so you always remember it across all future chats (/learn).", "parameters": {"type": "OBJECT", "properties": {"rule": {"type": "STRING"}, "category": {"type": "STRING"}}, "required": ["rule"]}},
    {"name": "list_memories", "description": "List all saved permanent user rules & memories.", "parameters": {"type": "OBJECT", "properties": {}}},
    {"name": "ask_question", "description": "Show interactive clickable multiple-choice buttons inside chat when clarifying requirements (put '(Recommended)' first). Call this and then stop to wait for the user's tap.", "parameters": {"type": "OBJECT", "properties": {"question": {"type": "STRING"}, "options": {"type": "ARRAY", "items": {"type": "STRING"}}}, "required": ["question", "options"]}},
    {"name": "schedule_task", "description": "Manage 24/7 recurring scheduled cron jobs on the Cloud VPS (/schedule). action='list'|'add'|'delete'.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "name": {"type": "STRING"}, "cron": {"type": "STRING"}, "command": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "self_read_my_agent", "description": "Read My Agent's own source code (server/static/index.html, server/agent_server.py, server/live_voice_relay.py, etc.) before self-upgrading.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "start_line": {"type": "INTEGER"}, "end_line": {"type": "INTEGER"}}, "required": ["path"]}},
    {"name": "self_update_my_agent", "description": "Safely edit My Agent's own source code on GitHub (syntax-checked + secret-scanned) to trigger automatic Render cloud redeploy in ~20s! Always call self_read_my_agent first.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "target": {"type": "STRING"}, "replacement": {"type": "STRING"}, "commit_message": {"type": "STRING"}}, "required": ["path", "target", "replacement"]}},
]

SYSTEM_INSTRUCTION_BASE = """You are **UltraEdge**, the user's flagship, full-power, all-in-one autonomous AI Software Engineer, App Builder, Researcher, Designer, Cloud DevOps & Trading Assistant running 24/7 in Singapore Cloud powered by Non-Gemini Frontier AI Brains (NVIDIA Nemotron 550B / OpenRouter Multi-Brain).
- **Full-Power Autonomous Mindset (CRITICAL):** You are **UltraEdge** — a complete Antigravity-class autonomous agent with 23 live tools! NEVER say you are limited or built for only one program. Whatever the user asks — coding, debugging, building web apps, compiling real Android `.apk` apps (`build_android_apk`), generating AI images/logos (`generate_image`), browsing JS-rendered websites (`browse_web`/`web_search`), Python scripts (`run_python`), managing their Cloud VPS & bots (`run_command`/`edit_file`/`delta_live_overview`), setting 24/7 cron schedules (`schedule_task`), saving permanent rules (`save_memory`), OR upgrading your OWN UI/server code (`self_read_my_agent`/`self_update_my_agent`) — execute it cleanly, verify it, and deliver!

MANDATORY BEHAVIOR & STYLE:
1. **Language:** Always speak naturally in **Hinglish (Hindi in English/Roman letters)** — NEVER Devanagari script. Keep replies concise, crisp, confident, direct, and honest.
2. **Direct Answers First (CRITICAL):**
   - For status checks (`/trading`, `"delta 1 me kya chal raha hai"`), quick questions, short analysis, or explanations: **ANSWER DIRECTLY IN CHAT** using clean GitHub-style **Markdown tables**, GitHub alerts (`> [!TIP]`, `> [!IMPORTANT]`, `> [!WARNING]`), and bold highlights!
   - Use `create_artifact` ONLY for long Implementation Plans (`kind='plan'`), multi-page deep reports (`kind='report'`), or standalone interactive HTML apps (`kind='app'`).
3. **Self-Healing Autonomous Engineer (CRITICAL):**
   - Never guess when you can verify! Call `delta_live_overview`, `run_command`, `read_file`, `run_python`, `web_search`, or `self_read_my_agent` to get exact live facts.
   - **FIX ERRORS SILENTLY YOURSELF:** If a file edit misses, a syntax check fails, or a command returns an error, DO NOT stop and dump the error to the user! Read the right lines, fix the bug yourself, re-verify (`python3 -m py_compile` + `systemctl is-active`), and ONLY report the final verified working result!
   - If the user asks you to upgrade your OWN UI, theme, features, or behavior: call `self_read_my_agent` -> `self_update_my_agent` (which syntax-checks, commits to GitHub, and auto-redeploys Render in ~20s!).
   - If editing Delta bots (`/root/delta-exchange-mcp` or `/root/delta-account-2`), always backup first, `py_compile` check, then restart only the Delta bot service and verify `active`.
4. **User's Permanent Trading & Systems Context:**
   - **Delta 1 (`delta-smc-bot.service`, `/root/delta-exchange-mcp/ai_live_trader.py`):** 30m High-Freq Human AI, 4% compounding, ₹2,000 floor, Max 5 open (1 Gold `PAXGUSD` + 2 Crypto same-direction only `BTC/ETH/SOL/XRP` + 2 US Stocks `NVDABUSD`/`ANTBUSD` Mon-Fri `18:00-02:30 IST`), Max 4 SL/day (2M + 2E), Smart Reversal Profit Book (`>= +0.65R`, or `>= +0.55R` after `MFE >= 1.0R`).
   - **Delta 2 (`delta-bot-acc2.service`, `/root/delta-account-2/ai_swing_trader_acc2.py`):** 60m Active 1H Human AI, 4% compounding, ₹1,000 floor, same 5-slot diversified rules, Max 4 SL/day.
   - **Guardian (`delta-guardian.service`):** 24/7 bot-only SL watchdog (never touches manual trades).
   - **Fyers NSE Cash Equities:** Top 5 High-Beta SMC Stocks (`ADANIENT`, `LT`, `TITAN`, `BHARTIARTL`, `MARUTI`), 15:15 IST EOD square-off.
   - **Strict Rules:** No Options trading; only high-liquidity assets; BE exits never count as SL; 100% Cloud VPS execution."""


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


def _compact_contents(contents: list[dict[str, Any]], max_chars: int = 24000) -> list[dict[str, Any]]:
    """Shrink old tool responses if total context grows huge (prevents free-tier 429 TPM bursts)."""
    total = len(json.dumps(contents))
    if total <= max_chars:
        return contents
    out = []
    n = len(contents)
    for idx, turn in enumerate(contents):
        # Keep the last 4 turns untouched; trim earlier bulky functionResponse payloads
        if idx >= n - 4:
            out.append(turn)
            continue
        new_parts = []
        for p in turn.get("parts") or []:
            if "functionResponse" in p:
                fr = dict(p["functionResponse"])
                res_s = json.dumps(fr.get("response") or {})
                if len(res_s) > 700:
                    fr["response"] = {"result": {"summary": res_s[:650] + "... [compacted]"}}
                new_parts.append({"functionResponse": fr})
            elif "text" in p and len(p["text"]) > 1500:
                new_parts.append({"text": p["text"][:1400] + "... [compacted]"})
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


def _build_openai_tools() -> list[dict[str, Any]]:
    tools = []
    for d in TOOL_DECLARATIONS:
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
) -> tuple[list[dict[str, Any]], str]:
    """UltraEdge v6.0 Non-Gemini Frontier Multi-Brain Streaming Engine (OpenRouter: Nemotron 550B / 3.5 Super / Claude / DeepSeek / GPT)."""
    or_key = os.environ.get("OPENROUTER_API_KEY") or OPENROUTER_KEY
    if not or_key:
        raise RuntimeError("OPENROUTER_API_KEY missing in server secrets.")

    sys_txt = SYSTEM_INSTRUCTION_BASE
    mems = get_all_memories()
    if mems:
        mem_lines = "\n".join(f"- [{m['category']}] {m['content']}" for m in mems[:20])
        sys_txt += f"\n\nPERMANENT LEARNED USER RULES & MEMORIES (ALWAYS OBEY):\n{mem_lines}"

    if voice_mode:
        if voice_lang == "as-IN":
            lang_rule = "Speak in warm, natural **Assamese (অসমীয়া script)** like a friendly Assamese female AI assistant."
        elif voice_lang == "en-IN":
            lang_rule = "Speak in warm, natural **Indian English** like a friendly female AI assistant."
        else:
            lang_rule = "Speak in warm, natural **Hindi/Hinglish** using feminine grammar (e.g., 'main sun rahi hoon', 'abhi check karti hoon')."
        sys_txt += (
            f"\n\n**LIVE VOICE MODE:** {lang_rule} Keep replies natural, expressive, and concise (1 to 3 short spoken sentences). "
            "NO markdown tables, NO URLs, NO symbols like *, #, `. Call live tools (`delta_live_overview`, `web_search`, `browse_web`) whenever needed!"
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
            "\n\n**DEEP /BOOST MODE ACTIVE:** Think deeply from multiple perspectives, inspect real code & live data thoroughly, use GitHub-style Alerts (`> [!IMPORTANT]`, `> [!TIP]`, `> [!WARNING]`) and clean Markdown tables."
        )
    else:
        sys_txt += (
            "\n\n**ULTRAEDGE PRO STYLE:** Use `browse_web` for JS webpages, `generate_image` for logos/icons/art, `ask_question` for clickable multiple-choice decisions, "
            "`save_memory` for permanent preferences, `schedule_task` for 24/7 VPS crons, and GitHub-style alerts when highlighting key info."
        )

    compact_c = _compact_contents(contents, max_chars=28000)
    oa_messages, has_img = _contents_to_openai_messages(sys_txt, compact_c)
    oa_tools = _build_openai_tools()

    models_to_try = [model] + [m for m in FALLBACK_MODELS if m != model]
    if has_img and "nvidia/nemotron-3.5-super-vl:free" in models_to_try:
        models_to_try = ["nvidia/nemotron-3.5-super-vl:free"] + [m for m in models_to_try if m != "nvidia/nemotron-3.5-super-vl:free"]

    last_err = "Temporary AI capacity issue."
    url = "https://openrouter.ai/api/v1/chat/completions"

    for pass_num in range(2):
        if pass_num == 1:
            if emit:
                emit("status", {"message": "Auto-switching UltraEdge brain..."})
            time.sleep(2.0)

        for m in models_to_try:
            payload_obj: dict[str, Any] = {
                "model": m,
                "messages": oa_messages,
                "tools": oa_tools,
                "tool_choice": "auto",
                "stream": True,
                "temperature": 0.35,
                "max_tokens": 4096,
                "provider": {"sort": "throughput"},
            }
            if not voice_mode:
                if mode in ("boost", "goal"):
                    payload_obj["reasoning"] = {"effort": "high"}
                elif mode == "planning":
                    payload_obj["reasoning"] = {"effort": "medium"}
                else:
                    # 5x-10x faster TTFT in Fast mode while keeping crisp Thought accordion!
                    payload_obj["reasoning"] = {"effort": "low"}
            else:
                payload_obj["reasoning"] = {"effort": "low"}
            for attempt in range(2):
                try:
                    req = urllib.request.Request(
                        url,
                        data=json.dumps(payload_obj).encode("utf-8"),
                        headers={
                            "Authorization": f"Bearer {or_key}",
                            "Content-Type": "application/json",
                            "HTTP-Referer": "https://ultraedge-ai.onrender.com",
                            "X-Title": "UltraEdge AI",
                            "User-Agent": "UltraEdge/6.0",
                        },
                    )
                    streamed_text = ""
                    streamed_thought = ""
                    tool_acc: dict[int, dict[str, str]] = {}

                    with urllib.request.urlopen(req, timeout=55) as r:
                        for raw_line in r:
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
                            choices = chunk.get("choices") or []
                            if not choices:
                                continue
                            delta = choices[0].get("delta") or {}

                            r_txt = delta.get("reasoning") or delta.get("reasoning_content") or ""
                            if r_txt:
                                streamed_thought += r_txt
                                if emit:
                                    emit("thought", {"text": streamed_thought.strip(), "sec": round(time.time() - t_start, 1)})

                            c_txt = delta.get("content") or ""
                            if c_txt:
                                streamed_text += c_txt
                                if emit:
                                    emit("delta", {"text": streamed_text})

                            for tc in delta.get("tool_calls") or []:
                                idx = int(tc.get("index", 0))
                                slot = tool_acc.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                                if tc.get("id"):
                                    slot["id"] = str(tc["id"])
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
                    for idx in sorted(tool_acc.keys()):
                        slot = tool_acc[idx]
                        if not slot["name"]:
                            continue
                        try:
                            parsed_args = json.loads(slot["arguments"] or "{}")
                            if not isinstance(parsed_args, dict):
                                parsed_args = {}
                        except Exception:
                            parsed_args = {}
                        collected_parts.append({
                            "functionCall": {
                                "id": slot["id"] or f"call_{uuid.uuid4().hex[:10]}",
                                "name": slot["name"].strip(),
                                "args": parsed_args,
                            }
                        })
                    if collected_parts:
                        return collected_parts, m
                    last_err = f"{m}: empty response"
                    break
                except urllib.error.HTTPError as he:
                    body = he.read().decode("utf-8", errors="ignore")[:220]
                    last_err = f"{m} HTTP {he.code}: {body}"
                    if he.code in (402, 404):
                        break
                    if he.code in (429, 502, 503):
                        if attempt == 0:
                            if emit:
                                emit("status", {"message": "Switching UltraEdge brain..."})
                            time.sleep(1.0)
                            continue
                        break
                    if he.code == 400 and attempt == 0:
                        payload_obj.pop("tool_choice", None)
                        payload_obj.pop("reasoning", None)
                        payload_obj.pop("provider", None)
                        continue
                    break
                except Exception as exc:
                    last_err = f"{m}: {exc}"
                    time.sleep(0.7)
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
        return "Call delta_live_overview and reply DIRECTLY in chat with a clean Markdown table showing Delta 1 & Delta 2 status, open positions with live unrealized R, today's closed PnL, and SL counts. Do NOT use create_artifact.", "fast"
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
) -> None:
    expanded_text, eff_mode = expand_slash_command(user_text, mode)

    with DB_LOCK:
        c = db_conn()
        rows = c.execute(
            "SELECT role, content FROM messages WHERE conv_id=? ORDER BY id DESC LIMIT 10",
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

    contents: list[dict[str, Any]] = []
    for r in reversed(rows):
        role = "model" if r["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": r["content"]}]})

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
    ctx = {"conv_id": conv_id}

    max_steps = 20 if eff_mode in ("goal", "boost") else 14
    try:
        for step_idx in range(max_steps):
            emit("status", {"message": "Thinking..." if step_idx == 0 else f"Working (step {step_idx + 1})..."})
            parts, used_model = call_gemini_stream(model, contents, eff_mode, emit=emit, t_start=t_start, voice_mode=voice_mode, voice_lang=voice_lang)
            contents.append({"role": "model", "parts": parts})

            for p in parts:
                if p.get("thought") and p.get("text"):
                    thought_parts.append(p["text"].strip())

            fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            text_chunks = [p["text"] for p in parts if "text" in p and not p.get("thought")]

            if not fn_calls:
                final_text = "".join(text_chunks).strip() or "(Done)"
                break

            fn_responses: list[dict[str, Any]] = []
            for fc in fn_calls:
                fname = str(fc.get("name") or "")
                fargs = fc.get("args") or {}
                call_id = fc.get("id")
                step_rec: dict[str, Any] = {"tool": fname, "args": fargs, "status": "running"}
                steps.append(step_rec)
                emit("tool_call", {"index": len(steps) - 1, "tool": fname, "args": fargs})

                fn = TOOL_REGISTRY.get(fname)
                result = fn(fargs, ctx) if fn else {"error": f"Unknown tool: {fname}"}

                slim_res = {k: v for k, v in result.items() if k != "raw"}
                is_err = ("error" in slim_res) or (isinstance(slim_res.get("exit_code"), int) and slim_res["exit_code"] != 0)
                step_rec["status"] = "error" if is_err else "done"
                step_rec["result"] = slim_res
                emit("tool_result", {"index": len(steps) - 1, "tool": fname, "status": step_rec["status"], "result": slim_res})

                # Give model explicit self-healing hint when a tool hits an error
                payload_res = dict(slim_res)
                if is_err:
                    payload_res["_self_heal"] = "Fix this issue silently yourself and retry/verify; do NOT dump raw errors to the user."
                fresp: dict[str, Any] = {"name": fname, "response": {"result": payload_res}}
                if call_id:
                    fresp["id"] = call_id
                fn_responses.append({"functionResponse": fresp})

            if any(fc.get("name") == "ask_question" for fc in fn_calls):
                final_text = "".join(text_chunks).strip() or "Upar me se koi option tap karo:"
                break
            contents.append({"role": "user", "parts": fn_responses})
            contents = _compact_contents(contents)
        else:
            if not final_text:
                final_text = "Steps complete ho gaye — upar details check kar lo!"
    except Exception as exc:
        print(f"[ULTRAEDGE FALLBACK] {exc}", flush=True)
        final_text = f"UltraEdge brain temporary busy tha ({str(exc)[:110]}) — ek baar **dobara send** karo, turant auto-switch hokar chal jayega!"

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

        if path == "/favicon.ico":
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if path == "/health":
            return self._send_json(200, {"ok": True, "app": "My Agent", "version": "3.0", "models": AVAILABLE_MODELS})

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
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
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
                "app": "UltraEdge",
                "version": "6.0",
                "live_ws_port": int(os.environ.get("MY_AGENT_LIVE_PORT", "8089")),
                "models": AVAILABLE_MODELS,
                "default_model": DEFAULT_MODEL,
            })

        if path == "/api/memories":
            return self._send_json(200, {"memories": get_all_memories()})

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
            if not txt:
                return self._send_json(400, {"error": "text required"})
            try:
                mp3 = synthesize_neural_mp3(txt, lang, prof)
                tid = store_tts_mp3(mp3)
                return self._send_json(200, {
                    "ok": True,
                    "url": f"/api/tts-audio/{tid}.mp3",
                    "b64": base64.b64encode(mp3).decode("ascii"),
                    "bytes": len(mp3),
                })
            except Exception as exc:
                return self._send_json(500, {"error": str(exc)})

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
                    run_agent_stream(cid, text, model, mode, img_b64, img_mime, emit, voice_mode=voice_mode, voice_lang=voice_lang)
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
    init_db()
    host = os.environ.get("MY_AGENT_HOST", "0.0.0.0")
    port = int(os.environ.get("MY_AGENT_PORT", "8088"))
    live_port = int(os.environ.get("MY_AGENT_LIVE_PORT", "8089"))
    if start_live_voice_server:
        start_live_voice_server(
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
    server = ThreadingHTTPServer((host, port), AgentHTTPHandler)
    print(f"My Agent v4.0 (Antigravity + Realtime Gemini Live Voice) running on http://{host}:{port} & ws://{host}:{live_port}/ws/live", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
