"""
Настройки приложения SpaceNews.
Используем pydantic-settings для удобного чтения переменных окружения.
"""
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "SpaceNews — Агрегатор космических новостей"
    VERSION: str = "0.1.0"

    # ── База данных ──────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./spacenews.db"

    # ── Планировщик ──────────────────────────────────────────────
    PARSE_INTERVAL_MINUTES: int = 120  # интервал запуска парсера (в минутах)

    # ── OpenAI / OpenRouter (опционально) ───────────────────────
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = ""          # "" = стандартный api.openai.com
    OPENAI_MODEL: str = "gpt-4o-mini"

    # ── Базовая директория проекта ──────────────────────────────
    BASE_DIR: Path = Path(__file__).resolve().parent.parent

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()