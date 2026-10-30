from typing import Any

from database.repository import get_connection, save_article
from mcp_server.sources.deeplearning_ai import (
    fetch_articles as fetch_deeplearning_articles,
)
from mcp_server.sources.guardian import (
    fetch_articles as fetch_guardian_articles,
)
from mcp_server.sources.mit_news import (
    fetch_articles as fetch_mit_articles,
)
from mcp_server.sources.techcrunch_ai import (
    fetch_articles as fetch_techcrunch_articles,
)


SOURCES = {
    "DeepLearning.AI": fetch_deeplearning_articles,
    "MIT News": fetch_mit_articles,
    "The Guardian": fetch_guardian_articles,
    "TechCrunch AI": fetch_techcrunch_articles,
}


def collect_all_sources(limit_per_source: int = 30) -> dict[str, Any]:
    """Fetch and save articles from each publisher independently."""
    if not 1 <= limit_per_source <= 100:
        raise ValueError("limit_per_source must be between 1 and 100")

    results: dict[str, Any] = {
        "sources": {},
        "total_fetched": 0,
        "total_saved_or_updated": 0,
        "failed_sources": [],
    }

    conn = get_connection()

    try:
        for source_name, fetcher in SOURCES.items():
            print(f"\nFetching {source_name}...")

            try:
                articles = fetcher(limit=limit_per_source)

                if not articles:
                    results["sources"][source_name] = {
                        "fetched": 0,
                        "saved_or_updated": 0,
                        "status": "empty",
                    }
                    print("  No articles returned.")
                    continue

                saved_count = 0

                for article in articles:
                    save_article(conn, article)
                    saved_count += 1

                # Commit each source separately so one source's failure
                # doesn't undo successful work from earlier sources.
                conn.commit()

                results["sources"][source_name] = {
                    "fetched": len(articles),
                    "saved_or_updated": saved_count,
                    "status": "success",
                }
                results["total_fetched"] += len(articles)
                results["total_saved_or_updated"] += saved_count

                print(
                    f"  Saved/updated {saved_count} articles."
                )

            except Exception as exc:
                conn.rollback()
                results["sources"][source_name] = {
                    "fetched": 0,
                    "saved_or_updated": 0,
                    "status": "failed",
                    "error": str(exc),
                }
                results["failed_sources"].append(source_name)
                print(f"  FAILED: {exc}")

    finally:
        conn.close()

    print("\n--- Collection summary ---")
    print(f"Total fetched: {results['total_fetched']}")
    print(f"Total saved/updated: {results['total_saved_or_updated']}")
    print(f"Failed sources: {results['failed_sources'] or 'None'}")

    return results


if __name__ == "__main__":
    collect_all_sources()
