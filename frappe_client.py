import os
import requests
from typing import Any, Dict

FRAPPE_BASE_URL = os.environ.get("FRAPPE_BASE_URL", "http://mysite.localhost:8001").rstrip("/")
FRAPPE_API_KEY = os.environ["FRAPPE_API_KEY"]
FRAPPE_API_SECRET = os.environ["FRAPPE_API_SECRET"]

session = requests.Session()
session.headers.update({
    "Authorization": f"token {FRAPPE_API_KEY}:{FRAPPE_API_SECRET}",
    "Content-Type": "application/json",
})

def call(method_path: str, params: Dict[str, Any]) -> Dict[str, Any]:
    url = f"{FRAPPE_BASE_URL}/api/method/{method_path}"
    r = session.post(url, json=params, timeout=20)

    # Better error message (very useful)
    if r.status_code >= 400:
        raise RuntimeError(f"Frappe HTTP {r.status_code}: {r.text}")

    data = r.json()
    return data.get("message", data)