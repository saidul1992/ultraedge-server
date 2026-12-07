#!/usr/bin/env python3
"""
My Agent v4.1 — Single-Port Cloud Gateway (Hugging Face Spaces / Render / Docker).
Runs `agent_server.py` internally on 127.0.0.1:8088 (HTTP/SSE) & 127.0.0.1:8089 (WS Live Voice),
and exposes BOTH seamlessly on ONE public port ($PORT, default 7860):
  - GET/POST/DELETE /*  -> http://127.0.0.1:8088/*  (zero-buffered SSE streaming!)
  - WS /ws/live         -> ws://127.0.0.1:8089/ws/live (bidirectional binary 16k/24k PCM!)
"""

from __future__ import annotations

import asyncio
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web

APP_DIR = Path(__file__).resolve().parent
PUBLIC_PORT = int(os.environ.get("PORT", "7860"))
INTERNAL_HTTP = "http://127.0.0.1:8088"
INTERNAL_WS = "ws://127.0.0.1:8089"


async def proxy_ws(request: web.Request) -> web.WebSocketResponse:
    ws_client = web.WebSocketResponse(max_msg_size=4 * 1024 * 1024, heartbeat=20)
    await ws_client.prepare(request)

    qs = request.query_string
    target = f"{INTERNAL_WS}{request.path}" + (f"?{qs}" if qs else "")

    try:
        async with ClientSession() as session:
            async with session.ws_connect(target, max_msg_size=4 * 1024 * 1024, heartbeat=20) as ws_up:
                async def c2u() -> None:
                    async for msg in ws_client:
                        if msg.type == WSMsgType.BINARY:
                            await ws_up.send_bytes(msg.data)
                        elif msg.type == WSMsgType.TEXT:
                            await ws_up.send_str(msg.data)
                        elif msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSING, WSMsgType.CLOSED):
                            break

                async def u2c() -> None:
                    async for msg in ws_up:
                        if msg.type == WSMsgType.BINARY:
                            await ws_client.send_bytes(msg.data)
                        elif msg.type == WSMsgType.TEXT:
                            await ws_client.send_str(msg.data)
                        elif msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSING, WSMsgType.CLOSED):
                            break

                t1 = asyncio.create_task(c2u())
                t2 = asyncio.create_task(u2c())
                _, pending = await asyncio.wait([t1, t2], return_when=asyncio.FIRST_COMPLETED)
                for p in pending:
                    p.cancel()
    except Exception:
        pass
    finally:
        if not ws_client.closed:
            await ws_client.close()
    return ws_client


async def proxy_http(request: web.Request) -> web.StreamResponse:
    # Handle WebSocket upgrade on /ws/live
    if request.path.startswith("/ws/") or request.headers.get("Upgrade", "").lower() == "websocket":
        return await proxy_ws(request)

    if request.path == "/health":
        return web.json_response({"ok": True, "service": "my-agent-cloud-gateway"})

    qs = request.query_string
    target = f"{INTERNAL_HTTP}{request.path}" + (f"?{qs}" if qs else "")
    fwd_headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in ("host", "content-length", "transfer-encoding", "connection")
    }
    body = await request.read()

    timeout = ClientTimeout(total=None, sock_connect=15, sock_read=None)
    session: ClientSession = request.app["http_session"]
    async with session.request(
        request.method,
        target,
        headers=fwd_headers,
        data=body if body else None,
        timeout=timeout,
        allow_redirects=False,
    ) as up:
        resp_headers = {
            k: v for k, v in up.headers.items()
            if k.lower() not in ("transfer-encoding", "connection", "content-length")
        }
        resp = web.StreamResponse(status=up.status, headers=resp_headers)
        await resp.prepare(request)
        try:
            async for chunk in up.content.iter_any():
                if chunk:
                    await resp.write(chunk)
        except (asyncio.CancelledError, ConnectionResetError):
            pass
        try:
            await resp.write_eof()
        except Exception:
            pass
        return resp


async def on_startup(app: web.Application) -> None:
    app["http_session"] = ClientSession()


async def on_cleanup(app: web.Application) -> None:
    await app["http_session"].close()


def spawn_backend() -> subprocess.Popen:
    env = os.environ.copy()
    env["MY_AGENT_HOST"] = "127.0.0.1"
    env["MY_AGENT_PORT"] = "8088"
    env["MY_AGENT_LIVE_PORT"] = "8089"
    proc = subprocess.Popen([sys.executable, str(APP_DIR / "agent_server.py")], env=env)
    return proc


def main() -> None:
    backend = spawn_backend()
    # Wait cleanly until internal port 8088 is listening (up to 15s) so ZERO startup 500s happen!
    for _ in range(60):
        try:
            with socket.create_connection(("127.0.0.1", 8088), timeout=0.25):
                break
        except OSError:
            time.sleep(0.25)

    app = web.Application(client_max_size=16 * 1024 * 1024)
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    app.router.add_route("*", "/{tail:.*}", proxy_http)

    print(f"[CloudGateway] My Agent v4.1 Unified HTTP + WSS listening on 0.0.0.0:{PUBLIC_PORT}", flush=True)
    try:
        web.run_app(app, host="0.0.0.0", port=PUBLIC_PORT, access_log=None)
    finally:
        try:
            backend.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
