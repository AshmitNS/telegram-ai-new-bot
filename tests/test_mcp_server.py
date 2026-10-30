
import asyncio

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    server_params = StdioServerParameters(
        command="python",
        args=["-m", "mcp_server.server"],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            print("\nStarting MCP news collection...")

            result = await session.call_tool(
                "collect_news",
                arguments={
                    "limit_per_source": 10,
                },
            )

            if result.isError:
                print("\nMCP ERROR:")
                for item in result.content:
                    print(item.text)
                return

            print("\nCollection result:")

            for item in result.content:
                if hasattr(item, "text"):
                    print(item.text)


if __name__ == "__main__":
    asyncio.run(main())
