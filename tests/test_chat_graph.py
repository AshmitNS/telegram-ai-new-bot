
import asyncio

from agent.chat_graph import build_chat_graph


async def main():
    print("Building AI News chat agent...")

    graph = await build_chat_graph()

    print("\nChat agent is ready.")

    response = await graph.ainvoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "Find articles about OpenAI."
                }
            ]
        }
    )

    print("\nAgent response:")

    for message in response["messages"]:
        if message.type == "ai" and message.content:
            print(message.content)


if __name__ == "__main__":
    asyncio.run(main())
