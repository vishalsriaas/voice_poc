import os
from typing import Any, Dict

from mcp.server.fastmcp import FastMCP  # common pattern in MCP python libs

from tools_customer import customer_search, customer_get
from tools_lead import create_lead

mcp = FastMCP("voice_poc_mcp")

@mcp.tool()
def customer_search_tool(query: str, lAimit: int = 5) -> Dict[str, Any]:
    """Search customers in Frappe"""
    return customer_search(query=query, limit=limit)

@mcp.tool()
def customer_get_tool(customer_id_or_name: str) -> Dict[str, Any]:
    """Get a single customer in Frappe"""
    return customer_get(customer_id_or_name=customer_id_or_name)


@mcp.tool()
def create_lead_tool(name: str, phone: str, source: str = "Voice Call", note: str | None = None) -> Dict[str, Any]:
    """Create a Lead in Frappe"""
    return create_lead(name=name, phone=phone, source=source, note=note)

if __name__ == "__main__":
    # Most MCP servers run over stdio OR HTTP depending on lib.
    # FastMCP typically supports HTTP transport:
    mcp.run(host="127.0.0.1", port=8001)
    