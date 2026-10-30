from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

from database.repository import get_connection
from app.config import get_settings


def previous_day_window(
    report_date: date | None = None,
) -> tuple[datetime, datetime]:
    """Return the previous local calendar day's UTC window."""
    settings = get_settings()
    timezone = ZoneInfo(settings.news_timezone)

    if report_date is None:
        report_date = datetime.now(timezone).date()

    previous_date = report_date - timedelta(days=1)

    start_local = datetime.combine(
        previous_date, time.min, tzinfo=timezone
    )
    end_local = datetime.combine(
        report_date, time.min, tzinfo=timezone
    )

    return (
        start_local.astimezone(ZoneInfo("UTC")),
        end_local.astimezone(ZoneInfo("UTC")),
    )


def get_articles_for_day(
    report_date: date | None = None,
    limit: int = 100,
) -> list[dict]:
    """Fetch articles published on the day before report_date."""
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")

    start_utc, end_utc = previous_day_window(report_date)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, title, source, url, published_at,
                       summary, content, topics
                FROM articles
                WHERE published_at >= %s
                  AND published_at < %s
                ORDER BY published_at DESC
                LIMIT %s
                """,
                (start_utc, end_utc, limit),
            )
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


if __name__ == "__main__":
    start_utc, end_utc = previous_day_window()
    print("Previous calendar day (Asia/Kolkata)")
    print("UTC start:", start_utc.isoformat())
    print("UTC end:  ", end_utc.isoformat())

    articles = get_articles_for_day()
    print(f"\nArticles found: {len(articles)}")
    for article in articles:
        print(
            f"- [{article['source']}] {article['title']}\n"
            f"  Published: {article['published_at']}\n"
            f"  URL: {article['url']}"
        )
