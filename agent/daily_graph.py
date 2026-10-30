from datetime import date, datetime
from typing import Any, TypedDict
from zoneinfo import ZoneInfo

from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph

from agent.relevance import filter_relevant_articles
from agent.retrieval import get_articles_for_day
from app.config import get_settings
from database.repository import get_connection
from mcp_server.tools import collect_all_sources


class BriefingState(TypedDict, total=False):
    report_date: date
    articles: list[dict[str, Any]]
    overview: str
    briefing: str
    briefing_id: int


def collect_articles(state: BriefingState) -> dict[str, Any]:
    """Refresh sources, then select relevant articles from the prior local day."""
    report_date = state["report_date"]

    collection_result = collect_all_sources(limit_per_source=30)
    print("Collection failures:", collection_result["failed_sources"])

    articles = get_articles_for_day(report_date=report_date)
    relevant = filter_relevant_articles(articles)

    print(f"Articles for the target day: {len(articles)}")
    print(f"Relevant articles: {len(relevant)}")

    return {"articles": relevant}


def generate_overview(state: BriefingState) -> dict[str, str]:
    """Generate a concise overview using only the collected article metadata."""
    settings = get_settings()

    if not settings.groq_api_key.strip():
        raise RuntimeError("GROQ_API_KEY is not configured")

    if not settings.groq_model.strip():
        raise RuntimeError("GROQ_MODEL is not configured")

    articles = state["articles"]

    if not articles:
        return {
            "overview": (
                "No articles passed the relevance filter for this briefing date. "
                "This may mean there was little coverage, or the filter needs tuning."
            )
        }

    # Limit prompt size and provide only available metadata.
    article_context = []
    for index, article in enumerate(articles[:30], start=1):
        article_context.append(
            f"{index}. Source: {article['source']}\n"
            f"Title: {article['title']}\n"
            f"Published: {article.get('published_at')}\n"
            f"Publisher summary: {article.get('summary') or 'Not available'}"
        )

    prompt = f"""
You are writing the overview for an AI news briefing dated
{state['report_date']}.

Use only the article metadata below. Do not invent facts, quotes,
statistics, events, or details not supported by the titles and summaries.
If a summary is missing or vague, be cautious and describe only what is known.
Group related developments where useful. Prioritize significant AI research,
model releases, AI products, business developments, and policy or safety news.
Write a concise overview in clear English, with 3–6 short bullet points.
Do not generate URLs or claim to have read the full articles.
If the available metadata is insufficient for a meaningful claim, say so.

ARTICLES:
{chr(10).join(article_context)}
"""

    model = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        temperature=0.2,
    )

    response = model.invoke(prompt)
    content = response.content

    if isinstance(content, str):
        overview = content.strip()
    else:
        overview = str(content).strip()

    if not overview:
        raise RuntimeError("Groq returned an empty overview")

    return {"overview": overview}


def save_briefing(state: BriefingState) -> dict[str, Any]:
    """Persist a draft briefing and its source article IDs."""
    report_date = state["report_date"]
    articles = state["articles"]

    # The overview comes from the LLM; titles and links come from the database.
    lines = [
        f"AI News Briefing — {report_date.isoformat()}",
        "",
        state["overview"],
        "",
        "Articles and original sources:",
    ]

    for article in articles:
        lines.append(
            f"- [{article['source']}] {article['title']}\n"
            f"  {article['url']}"
        )

    briefing = "\n".join(lines)
    article_ids = [article["id"] for article in articles]

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO daily_briefings (
                    report_date, timezone, summary, article_ids, status
                )
                VALUES (%s, %s, %s, %s, 'draft')
                ON CONFLICT (report_date, timezone)
                DO UPDATE SET
                    summary = CASE
                        WHEN daily_briefings.status = 'sent'
                        THEN daily_briefings.summary
                        ELSE EXCLUDED.summary
                    END,
                    article_ids = CASE
                        WHEN daily_briefings.status = 'sent'
                        THEN daily_briefings.article_ids
                        ELSE EXCLUDED.article_ids
                    END,
                    status = daily_briefings.status,
                    sent_at = daily_briefings.sent_at
                RETURNING id
                """,
                (
                    report_date,
                    get_settings().news_timezone,
                    briefing,
                    article_ids,
                ),
            )
            row = cur.fetchone()

        conn.commit()
        return {"briefing": briefing, "briefing_id": row["id"]}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def build_graph():
    graph = StateGraph(BriefingState)

    graph.add_node("collect_articles", collect_articles)
    graph.add_node("generate_overview", generate_overview)
    graph.add_node("save_briefing", save_briefing)

    graph.add_edge(START, "collect_articles")
    graph.add_edge("collect_articles", "generate_overview")
    graph.add_edge("generate_overview", "save_briefing")
    graph.add_edge("save_briefing", END)

    return graph.compile()


def run_daily_briefing(report_date: date | None = None) -> dict[str, Any]:
    settings = get_settings()

    if report_date is None:
        report_date = datetime.now(
            ZoneInfo(settings.news_timezone)
        ).date()

    graph = build_graph()
    return graph.invoke({"report_date": report_date})


if __name__ == "__main__":
    result = run_daily_briefing()

    print("\n" + "=" * 60)
    print(result["briefing"])
    print("=" * 60)
    print(f"\nSaved draft briefing ID: {result['briefing_id']}")
