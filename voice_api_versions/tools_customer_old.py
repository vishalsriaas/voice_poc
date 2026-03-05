from frappe_client import call

def customer_search(query: str, limit: int = 10):
    return call("voice_poc.api.customer.search", {"query": query, "limit": limit})

def customer_get(name: str):
    # change method path if yours is different
    return call("voice_poc.api.customer.get", {"name": name})
