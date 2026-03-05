from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import traceback

from tools_customer import customer_search

app = FastAPI()

class VoiceTextReq(BaseModel):
    text: str
    limit: int = 5

def extract_query(text: str) -> str:
    t = (text or "").strip()
    tl = t.lower()

    # Examples: "search customer Rahul", "find customer Rahul", "customer Rahul"
    prefixes = ["search customer", "find customer", "customer", "search", "find"]
    for p in prefixes:
        if tl.startswith(p):
            return t[len(p):].strip(" :,-")
    return t

@app.post("/voice-text")
async def voice_text(req: VoiceTextReq):
    try:
        user_text = req.text
        q = extract_query(user_text)

        res = customer_search(q, limit=req.limit)

        # return what we got from frappe
        return {
            "ok": True,
            "input_text": user_text,
            "query_extracted": q,
            "frappe_response": res,
        }

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "ok": False,
                "error": str(e),
                "traceback": traceback.format_exc(),
            },
        )
