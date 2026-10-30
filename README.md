# Telegram AI News Bot

A Telegram assistant for collecting, searching, and summarizing AI news. It uses a Groq-powered LangGraph agent with an MCP news server, PostgreSQL storage, and a scheduled daily briefing.

## Features

- Collects AI news from DeepLearning.AI, MIT News, The Guardian, and TechCrunch AI.
- Answers free-text questions using stored articles and search tools.
- Sends a daily briefing to configured Telegram users.
- Stores articles, briefings, job runs, and conversation history in PostgreSQL.
- Restricts bot access to an allowlist of Telegram user IDs.

## Requirements

- Python 3.12 or later
- Docker and Docker Compose (for the containerized run)
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- A Groq API key and a model name supported by `langchain-groq`
- A PostgreSQL database with SSL connectivity (for example, Supabase PostgreSQL)

## Configuration

Copy the example environment file and fill in the required values:

```sh
cp .env.example .env
```

| Variable | Required | Description |
| --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | Yes | Token for the Telegram bot. |
| `GROQ_API_KEY` | Yes | API key used by the chat and briefing agent. |
| `GROQ_MODEL` | Yes | Groq model identifier. |
| `DATABASE_URL` | Yes | PostgreSQL connection string. Connections require SSL. |
| `TELEGRAM_ALLOWED_USER_IDS` | Yes | Comma-separated Telegram user IDs allowed to use the bot and receive briefings. |
| `NEWS_TIMEZONE` | No | Timezone used for scheduling and date-based news retrieval. Defaults to `Asia/Kolkata`. |
| `NEWS_HOUR` | No | Daily briefing hour in 24-hour time. Defaults to `6`. |
| `NEWS_MINUTE` | No | Daily briefing minute. Defaults to `0`. |

Apply the schema in [`database/migrations/001_initial_schema.sql`](database/migrations/001_initial_schema.sql) to the PostgreSQL database before starting the bot. The Compose configuration starts only the bot; it does not provision PostgreSQL.

## Run with Docker Compose

After configuring `.env` and applying the database schema:

```sh
docker compose up --build -d
```

View logs:

```sh
docker compose logs -f telegram-ai-news-bot
```

Stop the bot:

```sh
docker compose down
```

The bot starts polling Telegram and schedules the daily briefing using `NEWS_TIMEZONE`, `NEWS_HOUR`, and `NEWS_MINUTE`.

## Run locally

Create and activate a virtual environment, install dependencies, and start the bot:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

Ensure `.env` is configured and the database schema has been applied first.

## Collect news manually

With the Docker Compose service running, trigger collection from all configured publishers:

```sh
docker compose exec telegram-ai-news-bot python -m mcp_server.tools
```

The MCP tools also support article search and retrieving articles for a publication date; the chat agent can invoke these tools when responding to questions.

## Project layout

- `app/`: Telegram application, configuration, handlers, and access control.
- `agent/`: LangGraph chat and briefing agents, prompts, and MCP client.
- `mcp_server/`: MCP server, news collection tools, and publisher integrations.
- `database/`: PostgreSQL models, repository functions, and schema migration.
- `scheduler/`: Daily briefing job and Telegram delivery.
- `tests/`: Test and smoke-test scripts.

## Security

Keep `.env` private and never commit API keys, bot tokens, database credentials, or other secrets. Use `TELEGRAM_ALLOWED_USER_IDS` to restrict access; an empty allowlist prevents the application from starting.
