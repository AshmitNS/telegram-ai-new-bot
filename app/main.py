
from telegram.ext import Application, MessageHandler, filters

from agent.chat_graph import build_chat_graph
from app.config import get_settings
from app.telegram_handlers import handle_message


async def post_init(application: Application) -> None:
    print("Initializing AI news chat agent...")
    application.bot_data["chat_graph"] = await build_chat_graph()
    print("AI news chat agent is ready.")


def main() -> None:
    settings = get_settings()

    if not settings.telegram_bot_token.strip():
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured")

    if not settings.groq_api_key.strip():
        raise RuntimeError("GROQ_API_KEY is not configured")

    if not settings.groq_model.strip():
        raise RuntimeError("GROQ_MODEL is not configured")

    if not settings.database_url.strip():
        raise RuntimeError("DATABASE_URL is not configured")

    if not settings.allowed_user_ids:
        raise RuntimeError(
            "TELEGRAM_ALLOWED_USER_IDS is empty. "
            "Configure at least your own Telegram user ID."
        )

    application = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .post_init(post_init)
        .build()
    )

    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message,
        )
    )

    print("Starting Telegram AI News Bot...")
    print(f"Timezone: {settings.news_timezone}")
    print(
        f"Daily briefing: "
        f"{settings.news_hour:02d}:{settings.news_minute:02d}"
    )

    application.run_polling()


if __name__ == "__main__":
    main()
