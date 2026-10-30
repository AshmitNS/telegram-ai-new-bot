
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram.ext import Application, MessageHandler, filters

from agent.chat_graph import build_chat_graph
from app.config import get_settings
from app.telegram_handlers import handle_message
from scheduler.daily_job import send_daily_briefing


async def post_init(application: Application) -> None:
    settings = get_settings()

    print("Initializing AI news chat agent...")
    application.bot_data["chat_graph"] = await build_chat_graph()
    print("AI news chat agent is ready.")

    scheduler = AsyncIOScheduler(
        timezone=ZoneInfo(settings.news_timezone)
    )

    scheduler.add_job(
        send_daily_briefing,
        trigger="cron",
        hour=settings.news_hour,
        minute=settings.news_minute,
        timezone=ZoneInfo(settings.news_timezone),
        args=[application],
        id="daily_news_briefing",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=3600,
    )

    scheduler.start()
    application.bot_data["scheduler"] = scheduler

    print(
        f"Daily briefing scheduled for "
        f"{settings.news_hour:02d}:{settings.news_minute:02d} "
        f"({settings.news_timezone})"
    )


async def post_shutdown(application: Application) -> None:
    scheduler = application.bot_data.get("scheduler")

    if scheduler and scheduler.running:
        scheduler.shutdown(wait=False)
        print("Daily briefing scheduler stopped.")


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
        .post_shutdown(post_shutdown)
        .build()
    )

    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message,
        )
    )

    print("Starting Telegram AI News Bot...")
    application.run_polling()


if __name__ == "__main__":
    main()
