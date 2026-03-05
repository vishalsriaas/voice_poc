import os
import traceback
from io import BytesIO

from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from elevenlabs.client import ElevenLabs

from tools_customer import customer_search, customer_get


from time import perf_counter
from io import BytesIO

app = FastAPI()

# ElevenLabs client
eleven = ElevenLabs(api_key=os.environ["ELEVENLABS_API_KEY"])
VOICE_ID = os.environ["ELEVENLABS_VOICE_ID"]

class VoiceTextReq(BaseModel):
    text: str
    limit: int = 5

def extract_query(text: str) -> str:
    t = (text or "").strip()
    tl = t.lower()
    prefixes = ["search customer", "find customer", "customer", "search", "find"]
    for p in prefixes:
        if tl.startswith(p):
            return t[len(p):].strip(" :,-")
    return t

def route_and_call_frappe(user_text: str, limit: int = 5) -> str:
    q = extract_query(user_text)
    res = customer_search(q, limit=limit)
    rows = res.get("rows") or []

    if not rows:
        return f"No customer found for {q}."

    names = [r.get("customer_name") or r.get("name") for r in rows]
    return "I found: " + ", ".join(names[:10])

@app.post("/voice-text")
async def voice_text(req: VoiceTextReq):
    try:
        reply_text = route_and_call_frappe(req.text, limit=req.limit)
        return {
            "ok": True,
            "input_text": req.text,
            "reply_text": reply_text,
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"ok": False, "error": str(e), "traceback": traceback.format_exc()},
        )






def agent_plan(user_text: str) -> dict:
    """
    Tool planner (agent brain).
    Start rule-based. Later replace with an LLM call.
    """
    t = (user_text or "").lower()

    # Examples:
    # "open customer Rahul", "details of customer Rahul"
    if "open" in t or "detail" in t or "details" in t:
        return {"tool": "customer_get", "args": {"customer": extract_query(user_text)}}

    # Default: search
    return {"tool": "customer_search", "args": {"query": extract_query(user_text), "limit": 10}}
    

def agent_execute(plan: dict) -> dict:
    tool = plan.get("tool")
    args = plan.get("args") or {}

    if tool == "customer_search":
        return customer_search(**args)
    if tool == "customer_get":
        return customer_get(**args)

    return {"ok": False, "error": f"Unknown tool: {tool}", "plan": plan}

def agent_reply(user_text: str, tool_res: dict) -> str:
    if tool_res is None:
        return "Sorry, I couldn't process that."
    if tool_res.get("ok") is False and tool_res.get("error"):
        return tool_res["error"]

    # search result
    rows = tool_res.get("rows") or []
    if rows:
        names = [r.get("customer_name") or r.get("name") for r in rows]
        return "I found: " + ", ".join(names[:10])

    # get result
    c = tool_res.get("customer")
    if c:
        return f"{c.get('customer_name')}, mobile {c.get('mobile_no')}, email {c.get('email_id')}."

    return "No results."

@app.post("/voice")
async def voice(audio: UploadFile = File(...), debug: int = 0, skip_tts: int = 0):
    """
    multipart/form-data: audio=@file.wav

    Query params:
      - debug=1     -> return JSON with STT text, reply text, timings, and optional base64 mp3
      - skip_tts=1  -> run only STT + Frappe (no TTS), returns JSON
    """
    t0 = perf_counter()

    def _read_all_bytes(x) -> bytes:
        # Handles file-like, bytes, or iterators/generators of chunks
        if x is None:
            return b""
        if hasattr(x, "read"):
            return x.read()
        if isinstance(x, (bytes, bytearray)):
            return bytes(x)
        try:
            return b"".join(chunk for chunk in x)
        except TypeError:
            return bytes(x)

    try:
        # -------------------------
        # 0) Read upload
        # -------------------------
        t_read0 = perf_counter()
        audio_bytes = await audio.read()
        t_read1 = perf_counter()

        if not audio_bytes:
            return JSONResponse(
                status_code=400,
                content={
                    "ok": False,
                    "failed_at": "read_audio",
                    "error": "Empty audio upload",
                },
            )

        # -------------------------
        # 1) STT
        # -------------------------
        t_stt0 = perf_counter()
        audio_io = BytesIO(audio_bytes)

        stt = eleven.speech_to_text.convert(
            file=audio_io,
            model_id="scribe_v2",
            diarize=False,
            tag_audio_events=False,
        )
        user_text = stt.text if hasattr(stt, "text") else str(stt)
        t_stt1 = perf_counter()

        if not user_text or not user_text.strip():
            return JSONResponse(
                status_code=500,
                content={
                    "ok": False,
                    "failed_at": "stt",
                    "error": "STT returned empty text",
                    "timings_ms": {
                        "read_audio": round((t_read1 - t_read0) * 1000, 2),
                        "stt": round((t_stt1 - t_stt0) * 1000, 2),
                    },
                },
            )

        # -------------------------
        # 2) Frappe MCP call
        # -------------------------
        t_frappe0 = perf_counter()
        #reply_text = route_and_call_frappe(user_text, limit=10) -- this is without agent -- now replaced with below 3 functions


        plan = agent_plan(user_text)
        tool_res = agent_execute(plan)
        reply_text = agent_reply(user_text, tool_res)
        t_frappe1 = perf_counter()

        if not reply_text or not str(reply_text).strip():
            return JSONResponse(
                status_code=500,
                content={
                    "ok": False,
                    "failed_at": "frappe_mcp",
                    "error": "Frappe MCP returned empty reply_text",
                    "user_text": user_text,
                    "timings_ms": {
                        "read_audio": round((t_read1 - t_read0) * 1000, 2),
                        "stt": round((t_stt1 - t_stt0) * 1000, 2),
                        "frappe_mcp": round((t_frappe1 - t_frappe0) * 1000, 2),
                    },
                },
            )

        # If you only want to validate STT + Frappe, stop here
        if skip_tts == 1 or debug == 1:
            # Optionally include TTS bytes in debug=1 (controlled below)
            payload = {
                "ok": True,
                "stages": {"stt": True, "frappe_mcp": True, "tts": False},
                "user_text": user_text,
                "reply_text": reply_text,
                "timings_ms": {
                    "read_audio": round((t_read1 - t_read0) * 1000, 2),
                    "stt": round((t_stt1 - t_stt0) * 1000, 2),
                    "frappe_mcp": round((t_frappe1 - t_frappe0) * 1000, 2),
                    "total": round((perf_counter() - t0) * 1000, 2),
                },
            }
            payload.update({"plan": plan, "tool_res": tool_res})
            # If skip_tts=1, return now
            if skip_tts == 1:
                return JSONResponse(content=payload)

        # -------------------------
        # 3) TTS
        # -------------------------
        t_tts0 = perf_counter()
        audio_out = eleven.text_to_speech.convert(
            voice_id=VOICE_ID,
            text=reply_text,
            model_id="eleven_multilingual_v2",
        )
        out_bytes = _read_all_bytes(audio_out)
        t_tts1 = perf_counter()

        if not out_bytes:
            return JSONResponse(
                status_code=500,
                content={
                    "ok": False,
                    "failed_at": "tts",
                    "error": "TTS returned empty audio bytes",
                    "user_text": user_text,
                    "reply_text": reply_text,
                    "timings_ms": {
                        "read_audio": round((t_read1 - t_read0) * 1000, 2),
                        "stt": round((t_stt1 - t_stt0) * 1000, 2),
                        "frappe_mcp": round((t_frappe1 - t_frappe0) * 1000, 2),
                        "tts": round((t_tts1 - t_tts0) * 1000, 2),
                        "total": round((perf_counter() - t0) * 1000, 2),
                    },
                },
            )

        # If debug=1, return JSON with base64 audio (optional)
        if debug == 1:
            import base64
            payload = {
                "ok": True,
                "stages": {"stt": True, "frappe_mcp": True, "tts": True},
                "user_text": user_text,
                "reply_text": reply_text,
                "audio_b64": base64.b64encode(out_bytes).decode("utf-8"),
                "audio_mime": "audio/mpeg",
                "timings_ms": {
                    "read_audio": round((t_read1 - t_read0) * 1000, 2),
                    "stt": round((t_stt1 - t_stt0) * 1000, 2),
                    "frappe_mcp": round((t_frappe1 - t_frappe0) * 1000, 2),
                    "tts": round((t_tts1 - t_tts0) * 1000, 2),
                    "total": round((perf_counter() - t0) * 1000, 2),
                },
            }
            payload.update({"plan": plan, "tool_res": tool_res})
            return JSONResponse(content=payload)

        # Normal success: return MP3 bytes
        return Response(content=out_bytes, media_type="audio/mpeg")

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "ok": False,
                "failed_at": "exception",
                "error": str(e),
                "traceback": traceback.format_exc(),
            },
        )