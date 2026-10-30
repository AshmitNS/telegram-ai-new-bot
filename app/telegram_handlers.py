
import re
import html

from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from agent.chat_graph import chat_with_news
from app.config import get_settings


def markdown_to_telegram_html(text: str) -> str:
    """Convert basic Markdown formatting into Telegram-compatible HTML."""

    text = html.escape(text)

    # Convert Markdown links: [label](https://example.com)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
        r'<a href="\2">\1</a>',
        text,
    )

    # Convert bold: **text**
    text = re.sub(
        r"\*\*(.+?)\*\*",
        r"<b>\1</b>",
        text,
        flags=re.DOTALL,
    )

    # Convert italic: *text*
    text = re.sub(
        r"(?<!\*)\*([^*\n]+)\*(?!\*)",
        r"<i>\1</i>",
        text,
    )

    # Convert inline code
    text = re.sub(
        r"`([^`]+)`",
        r"<code>\1</code>",
        text,
    )

    # Convert Markdown headings
    text = re.sub(
        r"^#{1,3}\s+(.+)$",
        r"<b>\1</b>",
        text,
        flags=re.MULTILINE,
    )

    # Convert bullet points
    text = re.sub(
        r"^[ \t]*[-*]\s+",
        "• ",
        text,
        flags=re.MULTILINE,
    )

    return text


def split_telegram_message(
    text: str,
    max_length: int = 4000,
) -> list[str]:
    """Split long messages without exceeding Telegram's message limit."""

    if len(text) <= max_length:
        return [text]

    chunks = []
    current = ""

    for paragraph in text.split("\n"):
        candidate = f"{current}\n{paragraph}" if current else paragraph

        if len(candidate) <= max_length:
            current = candidate
            continue

        if current:
            chunks.append(current)

        while len(paragraph) > max_length:
            chunks.append(paragraph[:max_length])
            paragraph = paragraph[max_length:]

        current = paragraph

    if current:
        chunks.append(current)

    return chunks


async def handle_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if not update.message or not update.effective_user:
        return

    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    user_message = update.message.text

    if not user_message or not user_message.strip():
        return

    settings = get_settings()

    if user_id not in settings.allowed_user_ids:
        await update.message.reply_text(
            "You are not authorized to use this bot."
        )
        return

    graph = context.application.bot_data.get("chat_graph")

    if graph is None:
        await update.message.reply_text(
            "The AI news assistant is not ready yet. Please try again shortly."
        )
        return

    try:
        await context.bot.send_chat_action(
            chat_id=chat_id,
            action=ChatAction.TYPING,
        )

        answer = await chat_with_news(
            graph=graph,
            user_message=user_message.strip(),
            telegram_user_id=user_id,
            chat_id=chat_id,
        )

        formatted_answer = markdown_to_telegram_html(answer)
        chunks = split_telegram_message(formatted_answer)

        for chunk in chunks:
            await update.message.reply_text(
                chunk,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )

    except Exception as exc:
        print(f"Telegram message handling error: {exc}")

        await update.message.reply_text(
            "Sorry, I encountered an error while processing your request. "
            "Please try again."
        )
