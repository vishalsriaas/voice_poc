from frappe_client import call

def customer_search(query: str, limit: int = 5):
    return call(
        "voice_poc.api.customer.search",
        {"query": query, "limit": limit},
    )

def customer_get(customer_id_or_name: str):
    return call(
        "voice_poc.api.customer.get",
        {"customer_id_or_name": customer_id_or_name},
    )