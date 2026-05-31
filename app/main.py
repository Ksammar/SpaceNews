"""
SpaceNews — Агрегатор космических новостей.

Точка входа FastAPI-приложения.
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db, SessionLocal
from app.crud import seed_default_sources
from app.scheduler import start_scheduler, stop_scheduler
from app.routers import news, pages

# ── Логирование ─────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("spacenews")


# ── Lifespan (старт / остановка) ───────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Вызывается при старте и завершении приложения."""
    logger.info("🚀 SpaceNews запускается...")

    # Инициализация БД
    init_db()
    logger.info("✅ База данных инициализирована.")

    # Заполнение начальными источниками
    db = SessionLocal()
    try:
        seed_default_sources(db)
    finally:
        db.close()

    # Запуск планировщика
    start_scheduler()
    logger.info("✅ Планировщик запущен.")

    yield

    # Остановка
    stop_scheduler()
    logger.info("👋 SpaceNews завершает работу.")


# ── Создание приложения ────────────────────────────────────────
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Агрегатор космических новостей: Россия, Наука, Частная космонавтика",
    lifespan=lifespan,
)

# ── Подключение роутеров ────────────────────────────────────────
app.include_router(pages.router)   # HTML-страницы
app.include_router(news.router)    # API /api/news


# ── Корневой эндпоинт (редирект на главную) ─────────────────────
@app.get("/health")
def health_check():
    """Health check endpoint для мониторинга."""
    return {"status": "ok", "app": settings.PROJECT_NAME, "version": settings.VERSION}


# ── Точка входа для uvicorn ─────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )