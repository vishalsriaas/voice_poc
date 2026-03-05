from frappe_client import call

def create_lead(name: str, phone: str, source: str = "Voice Call", note: str | None = None):
    payload = {
        "name": name,
        "phone": phone,
        "source": source,
        "note": note,
    }
    return call("voice_poc.api.lead.create", payload)