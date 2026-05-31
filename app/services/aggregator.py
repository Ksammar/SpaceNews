"""
Агрегатор новостей.

Главный оркестратор:
  1. Берёт все активные источники из БД
  2. Парсит каждый (RSS или HTML)
  3. Классифицирует каждую новость
  4. Переводит на русский язык (через OpenAI, если настроен)
  5. Сохраняет в БД (с дедупликацией)
"""
import asyncio
import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.config import settings
from app.crud import get_active_sources, create_article, article_exists
from app.classifier import rule_based_classify, openai_classify
from app.parsers.rss_parser import parse_rss_feed
from app.parsers.html_parser import parse_html_site

logger = logging.getLogger(__name__)


async def aggregate_all(db: Session) -> dict:
    """
    Главная функция: проходит по всем активным источникам,
    собирает, классифицирует и сохраняет новости.

    Возвращает статистику: {"total_found": N, "new_saved": N, "duplicates": N, "errors": N}
    """
    sources = get_active_sources(db)
    logger.info(f"[Aggregator] Найдено {len(sources)} активных источников.")

    stats = {
        "total_found": 0,
        "new_saved": 0,
        "duplicates": 0,
        "errors": 0,
        "source_results": [],
    }

    for source in sources:
        try:
            # ── 1. Парсинг ──────────────────────────────────────
            if source.source_type == "rss":
                raw_articles = parse_rss_feed(source.url)
            elif source.source_type == "html":
                raw_articles = parse_html_site(source.url)
            else:
                logger.warning(f"[Aggregator] Неизвестный тип '{source.source_type}' для '{source.name}'")
                continue

            source_found = len(raw_articles)
            stats["total_found"] += source_found
            source_new = 0
            source_dup = 0

            # ── 2. Классификация + сохранение ───────────────────
            for raw in raw_articles:
                # Дедупликация по URL
                if article_exists(db, raw["url"]):
                    source_dup += 1
                    stats["duplicates"] += 1
                    continue

                # Классификация
                try:
                    if settings.OPENAI_API_KEY:
                        category = await openai_classify(
                            raw["title"],
                            raw.get("summary", ""),
                            source.default_category,
                        )
                    else:
                        category = rule_based_classify(
                            raw["title"],
                            raw.get("summary", ""),
                            source.default_category,
                        )
                except Exception as e:
                    logger.error(f"[Aggregator] Ошибка классификации: {e}")
                    category = source.default_category or "science"

                # ── 3. Перевод на русский язык (через OpenAI) ─────────
                title = raw["title"]
                summary = raw.get("summary", "")

                if settings.OPENAI_API_KEY:
                    try:
                        translated = await _translate_to_russian(title, summary)
                        if translated:
                            title, summary = translated
                    except Exception as e:
                        logger.error(f"[Aggregator] Ошибка перевода: {e}")

                # Сохранение
                article_data = {
                    "title": title,
                    "url": raw["url"],
                    "summary": summary,
                    "image_url": raw.get("image_url"),
                    "category": category,
                    "source_id": source.id,
                    "published_at": raw.get("published_at"),
                }

                result = create_article(db, article_data)
                if result:
                    source_new += 1
                    stats["new_saved"] += 1

            stats["source_results"].append({
                "source": source.name,
                "found": source_found,
                "new": source_new,
                "duplicates": source_dup,
            })

            logger.info(
                f"[Aggregator] {source.name}: найдено={source_found}, "
                f"новых={source_new}, дублей={source_dup}"
            )

        except Exception as e:
            logger.error(f"[Aggregator] Ошибка при обработке '{source.name}': {e}")
            stats["errors"] += 1
            stats["source_results"].append({
                "source": source.name,
                "error": str(e),
            })

    logger.info(
        f"[Aggregator] Итого: найдено={stats['total_found']}, "
        f"новых={stats['new_saved']}, дублей={stats['duplicates']}, "
        f"ошибок={stats['errors']}"
    )

    return stats


async def _translate_to_russian(title: str, summary: str) -> tuple[str, str] | None:
    """
    Переводит заголовок и описание новости на русский язык через OpenAI.
    Возвращает (переведённый_заголовок, переведённое_описание) или None.
    """
    if not settings.OPENAI_API_KEY:
        return None

    try:
        from openai import AsyncOpenAI

        client_kwargs = {"api_key": settings.OPENAI_API_KEY}
        if settings.OPENAI_BASE_URL:
            client_kwargs["base_url"] = settings.OPENAI_BASE_URL
        client = AsyncOpenAI(**client_kwargs)

        prompt = f"""Переведи следующую новость о космосе на русский язык.
Сохрани смысл и факты, убери «воду». Верни ответ строго в формате:
ЗАГОЛОВОК: <переведённый заголовок>
ОПИСАНИЕ: <переведённое описание>

Заголовок: {title}
Описание: {summary[:1500]}

ЗАГОЛОВОК:"""

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.2,
        )

        text = response.choices[0].message.content.strip()

        # Парсим ответ
        lines = text.split("\n")
        translated_title = title
        translated_summary = summary

        for line in lines:
            line = line.strip()
            if line.startswith("ЗАГОЛОВОК:"):
                translated_title = line.replace("ЗАГОЛОВОК:", "", 1).strip()
            elif line.startswith("ОПИСАНИЕ:"):
                translated_summary = line.replace("ОПИСАНИЕ:", "", 1).strip()

        return translated_title, translated_summary

    except Exception as e:
        logger.error(f"[Translate] Ошибка перевода: {e}")
        return None


def run_aggregation(db: Session) -> dict:
    """Синхронная обёртка для запуска агрегации из планировщика."""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    # Если уже есть запущенный event loop — создаём новый таск
    if loop.is_running():
        # В APScheduler будем вызывать через executor
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, aggregate_all(db))
            return future.result(timeout=300)
    else:
        return loop.run_until_complete(aggregate_all(db))

