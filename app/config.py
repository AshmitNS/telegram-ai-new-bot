from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str = ""
    groq_api_key: str = ""
    groq_model: str = ""
    database_url: str = ""

    news_timezone: str = "Asia/Kolkata"
    news_hour: int = 6
    news_minute: int = 0

    telegram_allowed_user_ids: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def allowed_user_ids(self) -> set[int]:
        return {
            int(user_id.strip())
            for user_id in self.telegram_allowed_user_ids.split(",")
            if user_id.strip()
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()