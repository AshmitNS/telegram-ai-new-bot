from typing import Any


AI_KEYWORDS = [
    "artificial intelligence",
    "generative ai",
    "machine learning",
    "deep learning",
    "large language model",
    "llm",
    "neural network",
    " ai ",
    "ai ",
    "ai-",
    "chatgpt",
    "openai",
    "anthropic",
    "mistral",
    "deepmind",
    "agent",
    "agentic",
    "llama",
    "gemini",
    "claude",
    "copilot",
    "text-to-speech",
    "speech recognition",
    "voice ai",
    "computer vision",
    "robotics",
    "inference",
    "model training",
    "ai-generated",
    "ai companies",
]

EXCLUDE_TITLE_PHRASES = [
    "reader q&a",
    "send a question",
    "answers your questions",
]


def is_relevant(article: dict[str, Any]) -> bool:
    title = (article.get("title") or "").lower()
    summary = (article.get("summary") or "").lower()

    if any(phrase in title for phrase in EXCLUDE_TITLE_PHRASES):
        return False

    text = f" {title} {summary} "
    return any(keyword in text for keyword in AI_KEYWORDS)


def filter_relevant_articles(
    articles: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [article for article in articles if is_relevant(article)]


if __name__ == "__main__":
    from agent.retrieval import get_articles_for_day

    articles = get_articles_for_day()
    relevant = filter_relevant_articles(articles)

    print(f"Articles before filtering: {len(articles)}")
    print(f"Articles after filtering:  {len(relevant)}")

    print("\nIncluded:")
    for article in relevant:
        print(f"- [{article['source']}] {article['title']}")

    print("\nExcluded:")
    for article in articles:
        if not is_relevant(article):
            print(f"- [{article['source']}] {article['title']}")
