"""
Шаг 6: Автоматизация (фоновые задачи).

Используем APScheduler — встроенный планировщик, оптимальный для старта.
Запускает агрегацию новостей по расписанию (по умолчанию каждые 2 часа).

Для продакшена с масштабированием можно перейти на Celery + Redis.
"""
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.config import settings
from app.database import SessionLocal
from app.services.aggregator import run_aggregation

logger = logging.getLogger(__name__)

# Глобальный экземпляр планировщика
scheduler = BackgroundScheduler()


def _job_aggregate_news():
    """
    Задача планировщика: открывает сессию БД, запускает агрегацию,
    закрывает сессию.
    """
    logger.info("[Scheduler] Запускcheduled задачи: агрегация новостей...")
    db = SessionLocal()
    try:
        stats = run_aggregation(db)
        logger.info(f"[Scheduler] Задача завершена. Статистика: {stats}")
    except Exception as e:
        logger.error(f"[Scheduler] Ошибка: {e}")
    finally:
        db.close()


def start_scheduler():
    """
    Запуск планировщика. Вызывается при старте приложения.
    """
    interval_minutes = settings.PARSE_INTERVAL_MINUTES

    scheduler.add_job(
        _job_aggregate_news,
        trigger=IntervalTrigger(minutes=interval_minutes),
        id="aggregate_news",
        name=f"Агрегация новостей каждые {interval_minutes} мин",
        replace_existing=True,
        max_instances=1,  # Не допускать параллельных запусков
    )

    scheduler.start()
    logger.info(
        f"[Scheduler] Планировщик запущен. Интервал: каждые {interval_minutes} мин."
    )


def stop_scheduler():
    """Остановка планировщика. Вызывается при завершении приложения."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("[Scheduler] Планировщик остановлен.")


def trigger_manual_parse():
    """
    Ручной запуск агрегации (для админа через API).
    Запускает задачу немедленно в фоне.
    """
    scheduler.add_job(
        _job_aggregate_news,
        id="manual_parse",
        name="Ручной запуск агрегации",
        replace_existing=True,
    )
    logger.info("[Scheduler] Ручной запуск агрегации.")
    return {"status": "started", "message": "Агрегация запущена в фоне."}