"""
Шаг 2: Парсер HTML-страниц.

Для сайтов без RSS используем httpx + BeautifulSoup.
Каждый сайт имеет свою структуру — парсер адаптирован под
наиболее частые паттерны. При необходимости — добавляйте
новые CSS-селекторы для каждого источника.
"""
import logging
import re
from datetime import datetime
from typing import Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

logger = logging.getLogger(__name__)

# Таймаут для HTTP-запросов
HTTP_TIMEOUT = 15.0
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
}


def _extract_image_from_block(block, base_url: str) -> Optional[str]:
    """Извлечь URL картинки из HTML-блока."""
    img = block.find("img")
    if img:
        src = img.get("src") or img.get("data-src") or ""
        if src:
            return urljoin(base_url, src)
    return None


def _parse_date_from_text(text: str) -> Optional[datetime]:
    """Попытаться распарсить дату из текстовой строки."""
    if not text:
        return None
    try:
        return date_parser.parse(text, fuzzy=True)
    except (ValueError, TypeError):
        return None


# ── Парсеры для конкретных сайтов ───────────────────────────────

def _parse_roscosmos(html: str, base_url: str) -> list[dict]:
    """Парсер страницы пресс-центра Роскосмоса."""
    soup = BeautifulSoup(html, "lxml")
    articles = []

    # Роскосмос: блоки с классом .news-item или аналогичные
    for item in soup.select(".news-item, .press-item, article"):
        title_tag = item.select_one("h2, h3, .title, a")
        if not title_tag:
            continue

        title = title_tag.get_text(strip=True)
        link_tag = item.select_one("a[href]")
        if not link_tag:
            link_tag = title_tag if title_tag.name == "a" else None
        if not link_tag:
            continue

        link = urljoin(base_url, link_tag.get("href", ""))

        summary_tag = item.select_one("p, .description, .summary, .excerpt")
        summary = summary_tag.get_text(strip=True) if summary_tag else ""

        date_tag = item.select_one("time, .date, .datetime, span.date")
        pub_date = None
        if date_tag:
            date_text = date_tag.get("datetime") or date_tag.get_text(strip=True)
            pub_date = _parse_date_from_text(date_text)

        articles.append({
            "title": title,
            "url": link,
            "summary": summary[:2000],
            "image_url": _extract_image_from_block(item, base_url),
            "published_at": pub_date,
        })

    return articles


def _parse_spacex(html: str, base_url: str) -> list[dict]:
    """Парсер страницы обновлений SpaceX."""
    soup = BeautifulSoup(html, "lxml")
    articles = []

    for item in soup.select("article, .update-item, .post-item, div[class*='update']"):
        title_tag = item.select_one("h1, h2, h3, .title")
        if not title_tag:
            continue

        title = title_tag.get_text(strip=True)
        link_tag = item.select_one("a[href]")
        if not link_tag and title_tag.name == "a":
            link_tag = title_tag
        if not link_tag:
            continue

        link = urljoin(base_url, link_tag.get("href", ""))

        desc_tag = item.select_one("p, .description, .body")
        summary = desc_tag.get_text(strip=True) if desc_tag else ""

        articles.append({
            "title": title,
            "url": link,
            "summary": summary[:2000],
            "image_url": _extract_image_from_block(item, base_url),
            "published_at": None,
        })

    return articles


def _parse_generic(html: str, base_url: str) -> list[dict]:
    """
    Универсальный парсер: ищем любые статьи / новости
    по общим паттернам (<article>, <h2><a>, и т.д.)
    """
    soup = BeautifulSoup(html, "lxml")
    articles = []

    # Попробуем найти контейнер новостей
    containers = soup.select("article, .news, .posts, .articles, main")

    for container in containers:
        for item in container.select("article, .news-item, .post, li"):
            title_tag = item.select_one("h1, h2, h3, h4, a.title, a")
            if not title_tag:
                continue

            title = title_tag.get_text(strip=True)
            if len(title) < 5:
                continue

            link_tag = title_tag if title_tag.name == "a" else item.select_one("a[href]")
            if not link_tag:
                continue

            link = urljoin(base_url, link_tag.get("href", ""))
            if not link.startswith("http"):
                continue

            desc_tag = item.select_one("p, .desc, .excerpt, .summary")
            summary = desc_tag.get_text(strip=True) if desc_tag else ""

            articles.append({
                "title": title,
                "url": link,
                "summary": summary[:2000],
                "image_url": _extract_image_from_block(item, base_url),
                "published_at": None,
            })

    return articles


# ── Карта парсеров для конкретных сайтов ────────────────────────
SITE_PARSERS = {
    "roscosmos.ru": _parse_roscosmos,
    "spacex.com": _parse_spacex,
}


def _get_parser_for_url(url: str):
    """Определить, какой парсер использовать для данного URL."""
    for domain, parser_fn in SITE_PARSERS.items():
        if domain in url:
            return parser_fn
    return _parse_generic


def parse_html_site(url: str, timeout: int = HTTP_TIMEOUT) -> list[dict]:
    """
    Скачать HTML-страницу и извлечь статьи.

    Возвращает список словарей:
        {
            "title": str,
            "url": str,
            "summary": str,
            "image_url": str | None,
            "published_at": datetime | None,
        }
    """
    logger.info(f"[HTML] Загрузка страницы: {url}")

    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.get(url, headers=HEADERS)
            response.raise_for_status()
    except Exception as e:
        logger.error(f"[HTML] Ошибка загрузки {url}: {e}")
        return []

    html = response.text
    parser_fn = _get_parser_for_url(url)

    try:
        articles = parser_fn(html, url)
    except Exception as e:
        logger.error(f"[HTML] Ошибка парсинга {url}: {e}")
        return []

    # Убираем дубликаты по URL внутри одной страницы
    seen = set()
    unique = []
    for a in articles:
        if a["url"] not in seen:
            seen.add(a["url"])
            unique.append(a)

    logger.info(f"[HTML] Из страницы {url} извлечено {len(unique)} записей.")
    return unique