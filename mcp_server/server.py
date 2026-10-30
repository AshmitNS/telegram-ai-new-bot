
import json
import sys
from contextlib import redirect_stdout
from datetime import date
from typing import Any

from mcp.server.fastmcp import FastMCP

from agent.retrieval import get_articles_for_day
from database.repository import (
    get_connection,
    search_articles as db_search_articles,
)
from mcp_server.tools import collect_all_sources


# Create the MCP server
mcp = FastMCP("AI News Server")


@mcp.tool()
def collect_news(limit_per_source: int = 30) -> dict[str, Any]:
    """
    Fetch AI news from all configured publishers and save articles to Supabase.

    Args:
        limit_per_source: Maximum number of articles to fetch per source.
    """
    # MCP uses stdout for protocol messages.
    # Redirect collector print statements to stderr.
    with redirect_stdout(sys.stderr):
        result = collect_all_sources(limit_per_source=limit_per_source)

    return result


@mcp.tool()
def search_articles(query: str, limit: int = 10) -> list[dict[str, Any]]:
    """
    Search previously collected news articles by keyword or topic.

    Args:
        query: Keyword or phrase to search for.
        limit: Maximum number of results, from 1 to 100.
    """
    if not query.strip():
        raise ValueError("Search query cannot be empty")

    with get_connection() as conn:
        articles = db_search_articles(conn, query.strip(), limit)

    return articles


@mcp.tool()
def get_articles_for_news_date(
    news_date: str,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """
    Retrieve articles published on a specific calendar date in the configured
    news timezone (Asia/Kolkata by default).

    Args:
        news_date: News publication date in YYYY-MM-DD format.
        limit: Maximum number of articles, from 1 to 100.
    """
    requested_date = date.fromisoformat(news_date)

    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100")

    # Existing retrieval function interprets its argument as the briefing
    # date and returns the previous calendar day's articles.
    # Add one day to retrieve the requested news date.
    from datetime import timedelta

    briefing_date = requested_date + timedelta(days=1)

    articles = get_articles_for_day(
        report_date=briefing_date,
        limit=limit,
    )

    return articles


if __name__ == "__main__":
    mcp.run(transport="stdio")
