import os

from langchain_mcp_adapters.client import MultiServerMCPClient


async def get_mcp_tools():
    """Connect to the AI News MCP server and retrieve its tools."""

    client = MultiServerMCPClient(
        {
            "ai_news": {
                "transport": "stdio",
                "command": "python",
                "args": ["-m", "mcp_server.server"],
                "env": dict(os.environ),
            }
        }
    )

    return await client.get_tools()