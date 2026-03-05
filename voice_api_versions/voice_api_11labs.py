import os
from io import BytesIO
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import Response
from elevenlabs.client import ElevenLabs

from tools_customer import customer_search, customer_get

app = FastAPI()
eleven = ElevenLabs(api_key=os.environ["ELEVENLABS_API_KEY"])
VOICE_ID = os.environ["ELEVENLABS_VOICE_ID"]

def extract_query(text: str) -> str:
    parts = (text or "").split("customer", 1)
    if len(parts) == 2:
        return parts[1].strip(" :,-")
    return (text or "").strip()

@app.post("/voice")
async def voice(audio: UploadFile = File(...)):
    audio_bytes = await audio.read()
    audio_io = BytesIO(audio_bytes)

    stt = eleven.speech_to_text.convert(
        file=audio_io,
        model_id="scribe_v2",
        diarize=False,
        tag_audio_events=False,
    )
    user_text = stt.text if hasattr(stt, "text") else str(stt)

    q = extract_query(user_text)
    # basic routing: if user said "details", call get, else search
    if "detail" in user_text.lower() or "open" in user_text.lower():
        res = customer_get(q)
        if not res.get("ok"):
            reply = res.get("error", "Customer not found.")
        else:
            c = res["customer"]
            reply = f"{c.get('customer_name')}, mobile {c.get('mobile_no')}, email {c.get('email_id')}."
    else:
        res = customer_search(q, limit=10)
        rows = res.get("rows") or []
        if not rows:
            reply = f"No customer found for {q}."
        else:
            names = [r.get("customer_name") or r.get("name") for r in rows]
            reply = "I found: " + ", ".join(names[:10])

    audio_out = eleven.text_to_speech.convert(
        voice_id=VOICE_ID,
        text=reply,
        model_id="eleven_multilingual_v2",
    )
    out_bytes = audio_out.read() if hasattr(audio_out, "read") else bytes(audio_out)
    return Response(content=out_bytes, media_type="audio/mpeg")
