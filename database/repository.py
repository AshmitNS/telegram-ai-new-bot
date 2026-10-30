
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.config import get_settings
from database.models import Article


def get_connection() -> psycopg.Connection:
    """Open a connection to Supabase PostgreSQL."""
    settings = get_settings()
    if not settings.database_url.strip():
        raise RuntimeError("DATABASE_URL is not configured")

    return psycopg.connect(
        settings.database_url,
        connect_timeout=10,
        sslmode="require",
        row_factory=dict_row,
    )


def save_article(
    conn: psycopg.Connection,
    article: Article,
) -> dict[str, Any]:
    """Insert an article or update the existing article with the same URL."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO articles (
                title, source, url, published_at, content,
                summary, topics, content_hash
            )
            VALUES (
                %(title)s, %(source)s, %(url)s, %(published_at)s,
                %(content)s, %(summary)s, %(topics)s, %(content_hash)s
            )
            ON CONFLICT (url) DO UPDATE SET
                title = EXCLUDED.title,
                source = EXCLUDED.source,
                published_at = COALESCE(
                    EXCLUDED.published_at, articles.published_at
                ),
                content = COALESCE(EXCLUDED.content, articles.content),
                summary = COALESCE(EXCLUDED.summary, articles.summary),
                topics = EXCLUDED.topics,
                content_hash = COALESCE(
                    EXCLUDED.content_hash, articles.content_hash
                )
            RETURNING *
            """,
            {
                "title": article.title,
                "source": article.source,
                "url": article.url,
                "published_at": article.published_at,
                "content": article.content,
                "summary": article.summary,
                "topics": article.topics,
                "content_hash": article.content_hash,
            },
        )
        row = cur.fetchone()

    return dict(row)


def get_article_by_url(
    conn: psycopg.Connection,
    url: str,
) -> dict[str, Any] | None:
    """Retrieve one article using its original URL."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM articles WHERE url = %s",
            (url,),
        )
        row = cur.fetchone()

    return dict(row) if row else None


def search_articles(
    conn: psycopg.Connection,
    query: str,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Search article titles and content, newest publication dates first."""
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT *
            FROM articles
            WHERE title ILIKE %s
               OR COALESCE(content, '') ILIKE %s
               OR COALESCE(summary, '') ILIKE %s
            ORDER BY published_at DESC NULLS LAST, fetched_at DESC
            LIMIT %s
            """,
            (f"%{query}%", f"%{query}%", f"%{query}%", limit),
        )
        return [dict(row) for row in cur.fetchall()]


def save_conversation_message(
    telegram_user_id: int,
    chat_id: int,
    role: str,
    message: str,
    thread_id: str | None = None,
) -> None:
    """Save a user or assistant message to conversation history."""

    if role not in {"user", "assistant"}:
        raise ValueError("role must be 'user' or 'assistant'")

    if not message.strip():
        raise ValueError("message cannot be empty")

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO conversations (
                    telegram_user_id,
                    chat_id,
                    thread_id,
                    role,
                    message
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (telegram_user_id, chat_id, thread_id, role, message),
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_recent_conversation_messages(
    telegram_user_id: int,
    chat_id: int,
    limit: int = 20,
) -> list[dict[str, str]]:
    """Retrieve recent conversation messages in chronological order."""

    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT role, message
                FROM (
                    SELECT id, role, message, created_at
                    FROM conversations
                    WHERE telegram_user_id = %s
                      AND chat_id = %s
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s
                ) AS recent_messages
                ORDER BY created_at ASC, id ASC
                """,
                (telegram_user_id, chat_id, limit),
            )

            rows = cur.fetchall()

        return [
            {
                "role": row["role"],
                "content": row["message"],
            }
            for row in rows
        ]

    finally:
        conn.close()



def get_daily_briefing(report_date, timezone: str) -> dict[str, Any] | None:
    """Retrieve a saved briefing for a particular date and timezone."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT *
                FROM daily_briefings
                WHERE report_date = %s AND timezone = %s
                """,
                (report_date, timezone),
            )
            row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def mark_daily_briefing_sent(briefing_id: int) -> None:
    """Mark a briefing as sent after successful Telegram delivery."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE daily_briefings
                SET status = 'sent', sent_at = NOW()
                WHERE id = %s
                """,
                (briefing_id,),
            )
            if cur.rowcount != 1:
                raise ValueError(f"Briefing {briefing_id} was not found")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_job_run(job_name: str, report_date=None) -> int:
    """Create a job execution record."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO job_runs (job_name, report_date, status)
                VALUES (%s, %s, 'running')
                RETURNING id
                """,
                (job_name, report_date),
            )
            row = cur.fetchone()
        conn.commit()
        return row["id"]
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def finish_job_run(
    job_run_id: int,
    status: str,
    error_message: str | None = None,
    details: dict | None = None,
) -> None:
    """Finish a job execution and store its outcome."""
    if status not in {"success", "partial", "failed"}:
        raise ValueError("Invalid job status")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE job_runs
                SET status = %s,
                    finished_at = NOW(),
                    error_message = %s,
                    details = %s
                WHERE id = %s
                """,
                (
                    status,
                    error_message,
                    psycopg.types.json.Jsonb(details or {}),
                    job_run_id,
                ),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
