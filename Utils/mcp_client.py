# Utils/mcp_client.py
"""Real MCP Client using langchain-mcp-adapters connected to the 4 specialized FastMCP servers."""

import os
import sys
from pathlib import Path
from typing import Dict, List
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MCP_DIR = PROJECT_ROOT / "mcp_servers"

SERVER_SCRIPTS: Dict[str, Path] = {
    "news": MCP_DIR / "news_server.py",
    "market": MCP_DIR / "market_server.py",
    "fundamental": MCP_DIR / "fundamental_server.py",
    "quant": MCP_DIR / "quant_server.py",
}


def get_mcp_connections() -> Dict[str, Dict]:
    """Build stdio connection configs for each specialized FastMCP server."""
    return {
        name: {
            "transport": "stdio",
            "command": sys.executable,
            "args": [str(script_path)],
            "env": dict(os.environ),
        }
        for name, script_path in SERVER_SCRIPTS.items()
    }


def create_mcp_client() -> MultiServerMCPClient:
    """Create a MultiServerMCPClient configured for all 4 domain servers."""
    return MultiServerMCPClient(get_mcp_connections())


async def get_tools_for_server(server_name: str) -> List[BaseTool]:
    """Retrieve LangChain-compatible tools from a single specialized MCP server."""
    if server_name not in SERVER_SCRIPTS:
        raise ValueError(f"Unknown MCP server '{server_name}'. Available: {list(SERVER_SCRIPTS)}")
    client = MultiServerMCPClient({server_name: get_mcp_connections()[server_name]})
    return await client.get_tools(server_name=server_name)
