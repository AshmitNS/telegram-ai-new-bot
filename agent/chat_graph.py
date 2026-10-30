
from langchain_groq import ChatGroq
from langgraph.prebuilt import create_react_agent
from agent.prompts import CHAT_SYSTEM_PROMPT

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

    system_prompt = CHAT_SYSTEM_PROMPT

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
        limit=4,
    )

    messages = history + [
        {"role": "user", "content": user_message}
    ]

    # messages = [
    # {"role": "user", "content": user_message}
    # ]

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
