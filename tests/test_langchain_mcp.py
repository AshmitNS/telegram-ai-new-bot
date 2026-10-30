import asyncio
from agent.mcp_client import get_mcp_tools


async def main():
    print("Connecting to AI News MCP server...")

    tools = await get_mcp_tools()

    print("\nDiscovered MCP tools:")

    for tool in tools:
        print(f"- {tool.name}: {tool.description}")

    print(f"\nTotal tools discovered: {len(tools)}")


if __name__ == "__main__":
    asyncio.run(main())