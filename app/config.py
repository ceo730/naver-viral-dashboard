from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./naver_dashboard.db"

    # Naver API
    NAVER_CLIENT_ID: str = ""
    NAVER_CLIENT_SECRET: str = ""

    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""

    # Scheduler
    SCHEDULE_HOUR: int = 6
    SCHEDULE_MINUTE: int = 0

    # Monitoring
    API_REQUEST_DELAY: float = 0.5
    BROWSER_REQUEST_DELAY: float = 2.0
    SEARCH_DISPLAY_COUNT: int = 30
    RANK_CHANGE_THRESHOLD: int = 5

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
