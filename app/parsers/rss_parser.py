"""
Шаг 2: Парсер RSS-лент.

Используем feedparser для чтения RSS/Atom.
Извлекаем: заголовок, ссылку, дату, описание, картинку.
"""
import logging
from datetime import datetime
from typing import Optional

import feedparser
from dateutil import parser as date_parser

logger = logging.getLogger(__name__)


def _extract_image(entry) -> Optional[str]:
    """
    Попытаться извлечь URL картинки из записи RSS.
    Пробуем несколько стандартных мест.
    """
    # 1. media:thumbnail
    if hasattr(entry, "media_thumbnail") and entry.media_thumbnail:
        return entry.media_thumbnail[0].get("url")

    # 2. media:content
    if hasattr(entry, "media_content") and entry.media_content:
        for m in entry.media_content:
            if m.get("medium") == "image" or "image" in m.get("type", ""):
                return m.get("url")

    # 3. enclosure (если image/*)
    if hasattr(entry, "enclosures") and entry.enclosures:
        for enc in entry.enclosures:
            if enc.get("type", "").startswith("image/"):
                return enc.get("href") or enc.get("url")

    # 4. description (парсим <img src="...">)
    desc = getattr(entry, "description", "") or ""
    if "<img" in desc.lower():
        import re
        match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', desc, re.IGNORECASE)
        if match:
            return match.group(1)

    # 5. media:group > media:content
    if hasattr(entry, "media_group") and entry.media_group:
        for m in entry.media_group:
            if "image" in m.get("medium", ""):
                return m.get("url")

    return None


def _parse_date(entry) -> Optional[datetime]:
    """
    Извлечь и распарсить дату публикации из записи RSS.
    """
    for field in ("published", "updated", "created"):
        raw = getattr(entry, field, None)
        if raw:
            try:
                return date_parser.parse(raw)
            except (ValueError, TypeError):
                continue
    return None


def parse_rss_feed(url: str, timeout: int = 15) -> list[dict]:
    """
    Скачать и распарсить RSS-ленту.

    Возвращает список словарей:
        {
            "title": str,
            "url": str,
            "summary": str,
            "image_url": str | None,
            "published_at": datetime | None,
        }
    """
    logger.info(f"[RSS] Загрузка ленты: {url}")

    try:
        feed = feedparser.parse(url, request_headers={
            "User-Agent": "SpaceNews/0.1 (https://github.com/spacenews)"
        })
    except Exception as e:
        logger.error(f"[RSS] Ошибка загрузки {url}: {e}")
        return []

    if feed.bozo and not feed.entries:
        logger.warning(f"[RSS] Лента {url} повреждена или пуста.")
        return []

    articles = []

    for entry in feed.entries:
        title = getattr(entry, "title", "").strip()
        link = getattr(entry, "link", "").strip()

        if not title or not link:
            continue

        summary = ""
        if hasattr(entry, "summary"):
            # Убираем HTML-теги из summary
            import re
            summary = re.sub(r"<[^>]+>", "", entry.summary).strip()
        elif hasattr(entry, "description"):
            import re
            summary = re.sub(r"<[^>]+>", "", entry.description).strip()

        articles.append({
            "title": title,
            "url": link,
            "summary": summary[:2000] if summary else "",
            "image_url": _extract_image(entry),
            "published_at": _parse_date(entry),
        })

    logger.info(f"[RSS] Из ленты {url} извлечено {len(articles)} записей.")
    return articles