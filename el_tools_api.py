import os
import traceback
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from tools_customer import customer_search, customer_get
from tools_lead import create_lead

app = FastAPI(title="ElevenLabs Tool Server")

# Optional shared-secret auth between ElevenLabs Agent -> your tool server
ELEVEN_TOOLS_TOKEN = os.environ.get("ELEVEN_TOOLS_TOKEN", "").strip()

def _auth(x_eleven_token: str | None):
    if ELEVEN_TOOLS_TOKEN and (x_eleven_token != ELEVEN_TOOLS_TOKEN):
        raise HTTPException(status_code=401, detail="Unauthorized")

class CustomerSearchReq(BaseModel):
    query: str = Field(default="")
    limit: int = Field(default=5, ge=1, le=50)

class CustomerGetReq(BaseModel):
    customer_id_or_name: str = Field(..., min_length=1)

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/tools/customer_search")
def tool_customer_search(body: CustomerSearchReq, x_eleven_token: str | None = Header(default=None)):
    try:
        _auth(x_eleven_token)
        return customer_search(query=body.query, limit=body.limit)
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"ok": False, "tool": "customer_search", "error": str(e), "traceback": traceback.format_exc()},
        )

@app.post("/tools/customer_get")
def tool_customer_get(body: CustomerGetReq, x_eleven_token: str | None = Header(default=None)):
    try:
        _auth(x_eleven_token)

        # 1) try direct get first
        res = customer_get(customer_id_or_name=body.customer_id_or_name)
        if res.get("ok") is not False:
            return res

        # 2) fallback: search by the same text and pick first match
        s = customer_search(query=body.customer_id_or_name, limit=5)
        rows = s.get("rows") or []
        if not rows:
            return res  # keep original "not found"

        # pick the first exact match by customer_name if possible, else first row
        q = body.customer_id_or_name.strip().lower()
        best = None
        for r in rows:
            nm = (r.get("customer_name") or "").strip().lower()
            if nm == q:
                best = r
                break
        best = best or rows[0]

        # usually the id is in "name"
        cid = best.get("name") or best.get("customer")
        if not cid:
            return {"ok": False, "error": "Search returned row without customer id", "rows": rows}

        return customer_get(customer_id_or_name=cid)

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"ok": False, "tool": "customer_get", "error": str(e), "traceback": traceback.format_exc()},
        )

class CreateLeadReq(BaseModel):
    name: str = Field(..., min_length=1)
    phone: str = Field(..., min_length=6)
    source: str = Field(default="Voice Call")
    note: str | None = None


@app.post("/tools/create_lead")
def tool_create_lead(body: CreateLeadReq, x_eleven_token: str | None = Header(default=None)):
    try:
        _auth(x_eleven_token)

        res = create_lead(
            name=body.name,
            phone=body.phone,
            source=body.source,
            note=body.note,
        )

        # Expecting frappe returns something like {"lead_id": "..."} or wrapped
        # If your frappe_client.call already returns clean dict, just return res.
        return res

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"ok": False, "tool": "create_lead", "error": str(e), "traceback": traceback.format_exc()},
        )