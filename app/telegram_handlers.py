
from telegram import Update
from telegram.ext import ContextTypes

from agent.chat_graph import chat_with_news

from app.config import get_settings


async def handle_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if not update.message or not update.effective_user:
        return

    user_id = update.effective_user.id
    settings = get_settings()

    if user_id not in settings.allowed_user_ids:
        await update.message.reply_text(
            "You are not authorized to use this bot."
        )
        return
        
    chat_id = update.effective_chat.id
    user_message = update.message.text

    if not user_message or not user_message.strip():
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
            action="typing",
        )

        answer = await chat_with_news(
            graph=graph,
            user_message=user_message.strip(),
            telegram_user_id=user_id,
            chat_id=chat_id,
        )

        await update.message.reply_text(
            answer,
            disable_web_page_preview=True,
        )

    except Exception:
        await update.message.reply_text(
            "Sorry, I encountered an error while processing your request. Please try again."
        )
