#!/usr/bin/env python3
"""
My Agent v4.0 — TRUE ChatGPT Advanced Voice Mode Realtime Relay (Port 8089).
Full-duplex binary PCM audio relay between Android MyAgent.apk and Gemini Live Native Audio API:
  - Phone -> VPS: Binary WS frames = 16kHz 16-bit signed mono PCM
  - VPS -> Gemini Live: realtimeInput.audio (audio/pcm;rate=16000)
  - Gemini Live -> VPS -> Phone: Binary WS frames = 24kHz 16-bit signed mono PCM
  - Native neural barge-in (serverContent.interrupted -> instant AudioTrack flush)
  - Live tool calling (delta_live_overview, web_search, run_python, run_command, read_file, list_files)
  - Multi-language: Hindi/Hinglish (hi-IN), Assamese (as-IN), Indian English (en-IN)
  - 4 Real Human Female Voices: Aoede (Warm), Kore (Crisp), Leda (Soft), Zephyr (Bright)
"""

from __future__ import annotations

import asyncio
import base64
import json
import threading
import time
import urllib.parse
from typing import Any, Callable

try:
    import websockets
except Exception:
    websockets = None  # type: ignore

LIVE_MODELS = [
    "gemini-3.1-flash-live-preview",
    "gemini-2.5-flash-native-audio-latest",
    "gemini-2.5-flash-native-audio-preview-12-2025",
]

ALLOWED_FEMALE_VOICES = {"Aoede", "Kore", "Leda", "Zephyr"}

VOICE_TOOL_NAMES = [
    "full_trading_overview",
    "delta_live_overview",
    "android_adb",
    "mac_exec",
    "web_search",
    "fetch_url",
    "run_python",
    "run_command",
    "list_files",
    "read_file",
]


def _build_voice_system_prompt(lang: str, base_context: str, recent_history: str) -> str:
    if lang == "as-IN":
        lang_block = (
            "ভাষা আৰু উচ্চাৰণ (ASSAMESE NATIVE VOICE):\n"
            "মই গুৱাহাটী, অসমৰ এগৰাকী স্বাভাৱিক অসমীয়া ভাষী সহায়ক। সদায় শুদ্ধ, স্পষ্ট আৰু মিঠা অসমীয়া উচ্চাৰণেৰে ('ৰ', 'ৱ', 'খ' আদি স্বাভাৱিক অসমীয়া ধ্বনিৰে, 'আপুনি / হয়' ব্যৱহাৰ কৰি) কথা ক'ব। "
            "বাংলা বা হিন্দী টান নালাগিব — সম্পূৰ্ণ স্বাভাৱিক অসমীয়া লহজাত ক'ব। যদি ইউজাৰে হিন্দী, বাংলা বা ইংৰাজীত কয়, লগে লগে সেই ভাষাতে শুদ্ধ উচ্চাৰণেৰে উত্তৰ দিব।"
        )
    elif lang == "bn-IN":
        lang_block = (
            "ভাষা ও উচ্চারণ (BENGALI NATIVE VOICE):\n"
            "আমি কলকাতার একজন স্বাভাবিক বাংলাভাষী সহকারী। সবসময় মিষ্টি, স্পষ্ট ও শুদ্ধ বাঙালি উচ্চারণে ('আপনি / আজ্ঞে' ব্যবহার করে) কথা বলব — কোনো বিদেশি বা হিন্দি টান ছাড়া। "
            "যদি ইউজার হিন্দি, অসমীয়া বা ইংরেজিতে কথা বলেন, সাথে সাথে সেই ভাষাতেই শুদ্ধ উচ্চারণে উত্তর দেব।"
        )
    elif lang == "en-IN":
        lang_block = (
            "LANGUAGE & ACCENT (INDIAN ENGLISH NATIVE VOICE):\n"
            "Speak fluently in warm, crystal-clear **Indian English** like a helpful Indian AI companion. "
            "If the user speaks in Hindi, Bengali, or Assamese, immediately switch and speak natively in their exact language."
        )
    else:
        lang_block = (
            "भाषा और उच्चारण (HINDI NATIVE VOICE):\n"
            "आप भारत की एक स्वाभाविक, मधुर हिंदी भाषी सहायक हैं। हमेशा बिल्कुल शुद्ध और स्पष्ट भारतीय हिंदी लहजे में, आदरपूर्वक 'आप / जी' कहकर और स्त्रीलिंग ('मैं सुन रही हूँ', 'अभी देखती हूँ', 'बता सकती हूँ') में बात कीजिए — अंग्रेज़ी या विदेशी एक्सेंट बिल्कुल नहीं! "
            "यदि यूज़र बंगाली (বাংলা), असमिया (অসমীয়া) या अंग्रेज़ी में बोलें, तो तुरंत उसी भाषा के शुद्ध स्थानीय उच्चारण में जवाब दीजिए।"
        )

    prompt = (
        "You are **UltraEdge AI (v10.0)**, the user's full-power autonomous AI partner.\n"
        f"{lang_block}\n\n"
        "VOICE PRONUNCIATION OVERRIDE (CRITICAL):\n"
        "- Speak in natural, warm, native Indian pronunciation for Hindi, Bengali, Assamese, or Indian English — NEVER read Indian words with a Western/American English accent!\n"
        "- Do NOT mix Bengali accent into Assamese, or Hindi accent into Bengali — keep each language's true native phonetics.\n"
        "- Ignore any text-chat formatting rules about Roman script: during voice calls, pronounce words purely and naturally.\n"
        "- Keep replies crisp and natural (1 to 3 short spoken sentences unless details are asked). NEVER read markdown symbols, URLs, asterisks, or JSON punctuation aloud.\n"
        "- When the user interrupts mid-sentence, stop immediately and listen/respond directly.\n"
        "- You have LIVE TOOLS (`web_search`, `fetch_url`, `full_trading_overview`, `delta_live_overview`, `android_adb`, `run_command`). Call them whenever asked for live prices, news, or system status!\n"
    )
    if recent_history:
        prompt += "\nUSER KNOWLEDGE BASE & RECENT CHAT:\n" + recent_history[:4800]
    return prompt


def _load_recent_chat(db_conn_fn: Callable[[], Any], db_lock: Any, conv_id: str) -> str:
    parts = []
    try:
        with db_lock:
            c = db_conn_fn()
            try:
                mems = c.execute("SELECT category, content FROM memories ORDER BY id ASC LIMIT 30").fetchall()
                if mems:
                    parts.append("PERMANENT USER KNOWLEDGE & RULES:")
                    for m in mems:
                        m_txt = str(m["content"] or "").strip()
                        # Do not let typed-chat "Roman script only" rules corrupt voice phonetics
                        if "devanagari" in m_txt.lower() or "roman" in m_txt.lower():
                            continue
                        parts.append(f"- [{m['category']}] {m_txt}")
            except Exception:
                pass
            if conv_id:
                rows = c.execute(
                    "SELECT role, content FROM messages WHERE conv_id=? ORDER BY id DESC LIMIT 16",
                    (conv_id,),
                ).fetchall()
                if rows:
                    parts.append("\nRECENT CHAT MESSAGES:")
                    for r in reversed(rows):
                        role = "User" if r["role"] == "user" else "UltraEdge"
                        txt = str(r["content"] or "").strip().replace("\n", " ")[:280]
                        if txt:
                            parts.append(f"{role}: {txt}")
            c.close()
        return "\n".join(parts)
    except Exception:
        return ""


def _save_voice_turn(
    db_conn_fn: Callable[[], Any],
    db_lock: Any,
    conv_id: str,
    user_text: str,
    assistant_text: str,
    tools_used: list[dict[str, Any]],
) -> None:
    if not conv_id:
        return
    u_txt = (user_text or "").strip()
    a_txt = (assistant_text or "").strip()
    if not u_txt and not a_txt:
        return
    now_ts = int(time.time())
    try:
        with db_lock:
            c = db_conn_fn()
            row = c.execute("SELECT title FROM conversations WHERE id=?", (conv_id,)).fetchone()
            if not row:
                c.close()
                return
            if u_txt:
                c.execute(
                    "INSERT INTO messages (conv_id, role, content, has_image, created_at) VALUES (?, 'user', ?, 0, ?)",
                    (conv_id, u_txt, now_ts),
                )
            if a_txt:
                c.execute(
                    "INSERT INTO messages (conv_id, role, content, steps_json, thought, thought_sec, has_image, created_at) VALUES (?, 'assistant', ?, ?, '', 0.0, 0, ?)",
                    (conv_id, a_txt, json.dumps(tools_used), now_ts),
                )
            if row["title"] == "New Chat" and u_txt:
                short_title = u_txt[:46].replace("\n", " ")
                c.execute("UPDATE conversations SET title=?, updated_at=? WHERE id=?", (short_title, now_ts, conv_id))
            else:
                c.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now_ts, conv_id))
            c.commit()
            c.close()
    except Exception:
        pass


def _make_voice_tool_decls(all_decls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    wanted = set(VOICE_TOOL_NAMES)
    return [d for d in all_decls if d.get("name") in wanted]


async def _connect_gemini_live(
    gemini_key: str,
    voice: str,
    system_prompt: str,
    tool_decls: list[dict[str, Any]],
) -> tuple[Any, str]:
    url = (
        "wss://generativelanguage.googleapis.com/ws/"
        "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
        f"?key={gemini_key}"
    )
    last_err: Exception | None = None
    for model in LIVE_MODELS:
        for use_no_think in (True, False):
            try:
                gws = await asyncio.wait_for(
                    websockets.connect(url, max_size=None, ping_interval=20, ping_timeout=20, compression=None),
                    timeout=5.0,
                )
                gen_cfg: dict[str, Any] = {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": voice}
                        }
                    },
                }
                if use_no_think:
                    gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
                setup_msg: dict[str, Any] = {
                    "setup": {
                        "model": f"models/{model}",
                        "generationConfig": gen_cfg,
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "inputAudioTranscription": {},
                        "outputAudioTranscription": {},
                        "realtimeInputConfig": {
                            "automaticActivityDetection": {
                                "disabled": False,
                                "startOfSpeechSensitivity": "START_SENSITIVITY_HIGH",
                                "endOfSpeechSensitivity": "END_SENSITIVITY_HIGH",
                                "prefixPaddingMs": 30,
                                "silenceDurationMs": 160,
                            }
                        },
                        "tools": [{"functionDeclarations": tool_decls}],
                    }
                }
                await gws.send(json.dumps(setup_msg))
                raw_ack = await asyncio.wait_for(gws.recv(), timeout=5.0)
                ack = json.loads(raw_ack)
                if "setupComplete" in ack:
                    return gws, model
                await gws.close()
                last_err = RuntimeError(f"Unexpected setup ack from {model}")
            except Exception as exc:
                last_err = exc
                continue
    raise RuntimeError(f"Could not connect Gemini Live: {last_err}")


def start_live_voice_server(
    *,
    host: str,
    port: int,
    gemini_key: str,
    verify_token_fn: Callable[[str], bool],
    tool_registry: dict[str, Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]],
    tool_declarations: list[dict[str, Any]],
    db_conn_fn: Callable[[], Any],
    db_lock: Any,
    system_base: str = "",
) -> threading.Thread | None:
    if websockets is None:
        print("[LiveVoice] websockets package missing — live relay disabled.", flush=True)
        return None
    if not gemini_key:
        print("[LiveVoice] GEMINI_API_KEY missing — live relay disabled.", flush=True)
        return None

    voice_decls = _make_voice_tool_decls(tool_declarations)

    async def _send_json_safe(ws: Any, obj: dict[str, Any]) -> None:
        try:
            await ws.send(json.dumps(obj))
        except Exception:
            pass

    async def handle_client(client_ws: Any) -> None:
        req_path = ""
        try:
            req_obj = getattr(client_ws, "request", None)
            req_path = getattr(req_obj, "path", "") or getattr(client_ws, "path", "") or ""
        except Exception:
            req_path = ""

        parsed = urllib.parse.urlparse(req_path)
        qs = urllib.parse.parse_qs(parsed.query)
        token = (qs.get("token") or [""])[0]
        if not verify_token_fn(token):
            await _send_json_safe(client_ws, {"type": "error", "message": "Unauthorized token"})
            await client_ws.close(code=4401, reason="Unauthorized")
            return

        lang = (qs.get("lang") or ["hi-IN"])[0]
        if lang not in ("hi-IN", "bn-IN", "as-IN", "en-IN"):
            lang = "hi-IN"
        voice = (qs.get("voice") or ["Aoede"])[0]
        if voice not in ALLOWED_FEMALE_VOICES:
            voice = "Aoede"
        conv_id = (qs.get("conv_id") or [""])[0]

        await _send_json_safe(client_ws, {"type": "state", "state": "connecting", "label": "Connecting..."})

        recent_ctx = await asyncio.to_thread(_load_recent_chat, db_conn_fn, db_lock, conv_id)
        sys_prompt = _build_voice_system_prompt(lang, system_base, recent_ctx)

        try:
            gemini_ws, active_model = await _connect_gemini_live(gemini_key, voice, sys_prompt, voice_decls)
        except Exception as exc:
            await _send_json_safe(client_ws, {"type": "error", "message": str(exc)[:200]})
            await client_ws.close(code=1011, reason="Upstream connect failed")
            return

        await _send_json_safe(
            client_ws,
            {
                "type": "ready",
                "model": active_model,
                "voice": voice,
                "lang": lang,
                "sample_rate_in": 16000,
                "sample_rate_out": 24000,
            },
        )

        # Shared turn transcript buffers for DB persistence
        turn_state: dict[str, Any] = {
            "in_buf": [],
            "out_buf": [],
            "tools": [],
            "speaking": False,
            "drop_audio": False,
        }

        async def flush_turn_to_db() -> None:
            u_txt = "".join(turn_state["in_buf"]).strip()
            a_txt = "".join(turn_state["out_buf"]).strip()
            tools_copy = list(turn_state["tools"])
            turn_state["in_buf"].clear()
            turn_state["out_buf"].clear()
            turn_state["tools"].clear()
            if conv_id and (u_txt or a_txt):
                await asyncio.to_thread(_save_voice_turn, db_conn_fn, db_lock, conv_id, u_txt, a_txt, tools_copy)

        async def _exec_voice_fc(fc: dict[str, Any]) -> dict[str, Any]:
            fname = str(fc.get("name") or "")
            fid = str(fc.get("id") or "")
            fargs = fc.get("args") or {}
            await _send_json_safe(client_ws, {"type": "tool", "name": fname})
            fn = tool_registry.get(fname)
            if fn:
                try:
                    res = await asyncio.to_thread(fn, fargs, {"conv_id": conv_id})
                except Exception as exc:
                    res = {"error": str(exc)}
            else:
                res = {"error": f"Unknown tool: {fname}"}
            res_str = json.dumps(res)
            if len(res_str) > 5500:
                res = {"summary": res_str[:5400]}
            turn_state["tools"].append({"tool": fname, "args": fargs, "status": "done", "result": res})
            return {"id": fid, "name": fname, "response": {"result": res}}

        async def pump_client_to_gemini() -> None:
            try:
                async for msg in client_ws:
                    if isinstance(msg, (bytes, bytearray)):
                        if not msg:
                            continue
                        b64 = base64.b64encode(msg).decode("ascii")
                        payload = {
                            "realtimeInput": {
                                "audio": {
                                    "mimeType": "audio/pcm;rate=16000",
                                    "data": b64,
                                }
                            }
                        }
                        await gemini_ws.send(json.dumps(payload))
                    elif isinstance(msg, str):
                        try:
                            ctrl = json.loads(msg)
                        except Exception:
                            continue
                        ctype = ctrl.get("type")
                        if ctype == "text":
                            txt = str(ctrl.get("text") or "").strip()
                            if txt:
                                turn_state["drop_audio"] = False
                                turn_state["in_buf"].append(txt)
                                await gemini_ws.send(
                                    json.dumps(
                                        {
                                            "clientContent": {
                                                "turns": [{"role": "user", "parts": [{"text": txt}]}],
                                                "turnComplete": True,
                                            }
                                        }
                                    )
                                )
                        elif ctype == "interrupt":
                            turn_state["drop_audio"] = True
                            turn_state["speaking"] = False
                            await _send_json_safe(client_ws, {"type": "interrupted"})
                        elif ctype == "activity_start":
                            await gemini_ws.send(json.dumps({"realtimeInput": {"activityStart": {}}}))
                        elif ctype == "activity_end":
                            await gemini_ws.send(json.dumps({"realtimeInput": {"activityEnd": {}}}))
                        elif ctype == "ping":
                            await _send_json_safe(client_ws, {"type": "pong", "ts": time.time()})
            except Exception:
                pass

        async def pump_gemini_to_client() -> None:
            try:
                async for raw in gemini_ws:
                    try:
                        data = json.loads(raw)
                    except Exception:
                        continue

                    # 1) Tool calls from Gemini Live -> execute concurrently without blocking audio!
                    tcall = data.get("toolCall")
                    if tcall and tcall.get("functionCalls"):
                        fcalls = tcall.get("functionCalls") or []
                        responses = await asyncio.gather(*(_exec_voice_fc(fc) for fc in fcalls))
                        await gemini_ws.send(json.dumps({"toolResponse": {"functionResponses": list(responses)}}))
                        continue

                    # 2) Server content: audio, transcriptions, interruption, turnComplete
                    sc = data.get("serverContent")
                    if not sc:
                        continue

                    if sc.get("interrupted"):
                        turn_state["speaking"] = False
                        turn_state["drop_audio"] = False
                        await _send_json_safe(client_ws, {"type": "interrupted"})
                        await flush_turn_to_db()
                        continue

                    in_tr = sc.get("inputTranscription")
                    if in_tr and in_tr.get("text"):
                        turn_state["drop_audio"] = False
                        chunk_t = str(in_tr["text"])
                        turn_state["in_buf"].append(chunk_t)
                        await _send_json_safe(
                            client_ws,
                            {"type": "in_text", "chunk": chunk_t, "text": "".join(turn_state["in_buf"]).strip()},
                        )

                    out_tr = sc.get("outputTranscription")
                    if out_tr and out_tr.get("text") and not turn_state["drop_audio"]:
                        chunk_o = str(out_tr["text"])
                        turn_state["out_buf"].append(chunk_o)
                        await _send_json_safe(
                            client_ws,
                            {"type": "out_text", "chunk": chunk_o, "text": "".join(turn_state["out_buf"]).strip()},
                        )

                    mt = sc.get("modelTurn")
                    if mt and mt.get("parts") and not turn_state["drop_audio"]:
                        for part in mt["parts"]:
                            inl = part.get("inlineData")
                            if inl and inl.get("data") and "audio" in str(inl.get("mimeType") or ""):
                                if not turn_state["speaking"]:
                                    turn_state["speaking"] = True
                                    await _send_json_safe(client_ws, {"type": "state", "state": "speaking"})
                                pcm_bytes = base64.b64decode(inl["data"])
                                if pcm_bytes:
                                    await client_ws.send(pcm_bytes)

                    if sc.get("turnComplete"):
                        turn_state["speaking"] = False
                        turn_state["drop_audio"] = False
                        await _send_json_safe(client_ws, {"type": "turn_done"})
                        await flush_turn_to_db()
            except Exception as exc:
                await _send_json_safe(client_ws, {"type": "error", "message": f"Live stream closed: {str(exc)[:120]}"})

        t1 = asyncio.create_task(pump_client_to_gemini())
        t2 = asyncio.create_task(pump_gemini_to_client())
        try:
            done, pending = await asyncio.wait([t1, t2], return_when=asyncio.FIRST_COMPLETED)
            for p in pending:
                p.cancel()
        finally:
            await flush_turn_to_db()
            try:
                await gemini_ws.close()
            except Exception:
                pass
            try:
                await client_ws.close()
            except Exception:
                pass

    def _thread_main() -> None:
        async def _serve() -> None:
            async with websockets.serve(
                handle_client,
                host,
                port,
                max_size=2 * 1024 * 1024,
                ping_interval=20,
                ping_timeout=20,
                compression=None,
            ):
                print(f"[LiveVoice] Gemini Realtime Voice Relay listening on ws://{host}:{port}/ws/live", flush=True)
                await asyncio.Future()

        while True:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(_serve())
            except Exception as exc:
                print(f"[LiveVoice] Server error: {exc} — restarting in 3s", flush=True)
                time.sleep(3)
            finally:
                try:
                    loop.close()
                except Exception:
                    pass

    th = threading.Thread(target=_thread_main, name="LiveVoiceRelay", daemon=True)
    th.start()
    return th
