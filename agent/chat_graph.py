
from langchain_groq import ChatGroq
from langgraph.prebuilt import create_react_agent

from agent.mcp_client import get_mcp_tools
from app.config import get_settings
from database.repository import (
    get_recent_conversation_messages,
    save_conversation_message,
)


async def build_chat_graph():
    settings = get_settings()

    if not settings.groq_api_key.strip():
        raise RuntimeError("GROQ_API_KEY is not configured")
    if not settings.groq_model.strip():
        raise RuntimeError("GROQ_MODEL is not configured")

    tools = await get_mcp_tools()

    model = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        temperature=0.2,
    )

    system_prompt = """
You are an AI news research assistant.
You have access to tools that collect, search, and retrieve
AI news articles stored in the database.

Instructions:
1. Use search_articles when the user asks about a topic,
   company, person, model, or AI development.
2. Use get_articles_for_news_date when the user specifies
   a particular publication date.
3. Use collect_news only when the user explicitly asks
   to refresh or collect the latest news.
4. Never invent article titles, publication dates,
   publishers, facts, or URLs.
5. Base your answers on the articles returned by the tools.
6. Include original article URLs whenever relevant.
7. If no matching articles are found, say so clearly.
8. Use the supplied conversation history to understand
   follow-up questions.
9. For comparisons, retrieve the relevant articles first.

Be concise, clear, and factual.
"""

    return create_react_agent(
        model=model,
        tools=tools,
        prompt=system_prompt,
    )


def _extract_answer(result: dict) -> str:
    messages = result.get("messages", [])

    for message in reversed(messages):
        if getattr(message, "type", None) == "ai":
            content = message.content

            if isinstance(content, str):
                return content.strip()

            if isinstance(content, list):
                parts = [
                    item["text"]
                    for item in content
                    if isinstance(item, dict) and item.get("text")
                ]
                return "\n".join(parts).strip()

    return "I couldn't generate a response. Please try again."


async def chat_with_news(
    graph,
    user_message: str,
    telegram_user_id: int,
    chat_id: int,
) -> str:
    history = get_recent_conversation_messages(
        telegram_user_id=telegram_user_id,
        chat_id=chat_id,
        limit=20,
    )

    messages = history + [
        {"role": "user", "content": user_message}
    ]

    result = await graph.ainvoke({"messages": messages})
    answer = _extract_answer(result)

    # Save only the user message and final assistant answer.
    save_conversation_message(
        telegram_user_id=telegram_user_id,
        chat_id=chat_id,
        role="user",
        message=user_message,
        thread_id=str(chat_id),
    )

    save_conversation_message(
        telegram_user_id=telegram_user_id,
        chat_id=chat_id,
        role="assistant",
        message=answer,
        thread_id=str(chat_id),
    )

    return answer
