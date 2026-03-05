import os
import requests
from typing import Any, Dict

FRAPPE_BASE_URL = os.environ.get("FRAPPE_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
FRAPPE_API_KEY = os.environ["FRAPPE_API_KEY"]
FRAPPE_API_SECRET = os.environ["FRAPPE_API_SECRET"]
FRAPPE_SITE = os.environ.get("FRAPPE_SITE")  # e.g. mysite.localhost

session = requests.Session()
session.headers.update({
    "Authorization": f"token {FRAPPE_API_KEY}:{FRAPPE_API_SECRET}",
    "Content-Type": "application/json",
})
if FRAPPE_SITE:
    session.headers.update({"Host": FRAPPE_SITE})

def call(method_path: str, params: Dict[str, Any]) -> Dict[str, Any]:
    url = f"{FRAPPE_BASE_URL}/api/method/{method_path}"
    r = session.post(url, json=params, timeout=20)
    r.raise_for_status()
    data = r.json()
    return data.get("message", data)
