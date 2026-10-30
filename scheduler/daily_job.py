
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

from agent.daily_graph import run_daily_briefing
from app.config import get_settings
from database.repository import (
    create_job_run,
    finish_job_run,
    get_daily_briefing,
    mark_daily_briefing_sent,
)


def split_message(text: str, max_length: int = 3900) -> list[str]:
    """Split a briefing into Telegram-safe plain-text messages."""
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


async def send_daily_briefing(application) -> None:
    """Generate, save, and deliver the previous day's news briefing."""
    settings = get_settings()
    timezone = ZoneInfo(settings.news_timezone)
    report_date = datetime.now(timezone).date()

    recipients = settings.allowed_user_ids
    if not recipients:
        raise RuntimeError("No Telegram recipients are configured")

    # Avoid regenerating or sending a briefing that was already delivered.
    existing = get_daily_briefing(
        report_date=report_date,
        timezone=settings.news_timezone,
    )

    if existing and existing["status"] == "sent":
        print(f"Briefing for {report_date} was already sent. Skipping.")
        return

    job_run_id = create_job_run(
        job_name="daily_news_briefing",
        report_date=report_date,
    )

    try:
        # The graph uses synchronous database and model calls.
        result = await asyncio.to_thread(
            run_daily_briefing,
            report_date,
        )

        briefing = result["briefing"]
        briefing_id = result["briefing_id"]

        if not briefing.strip():
            raise RuntimeError("Generated briefing is empty")

        messages = split_message(briefing)

        for recipient in sorted(recipients):
            for message in messages:
                await application.bot.send_message(
                    chat_id=recipient,
                    text=message,
                    disable_web_page_preview=True,
                )

        # Mark sent only after all Telegram deliveries succeed.
        mark_daily_briefing_sent(briefing_id)

        finish_job_run(
            job_run_id=job_run_id,
            status="success",
            details={
                "briefing_id": briefing_id,
                "report_date": report_date.isoformat(),
                "recipients": sorted(recipients),
                "messages_sent_per_recipient": len(messages),
            },
        )

        print(f"Daily briefing for {report_date} sent successfully.")

    except Exception as exc:
        finish_job_run(
            job_run_id=job_run_id,
            status="failed",
            error_message=str(exc)[:2000],
            details={"report_date": report_date.isoformat()},
        )
        print(f"Daily briefing failed: {exc}")
        raise
