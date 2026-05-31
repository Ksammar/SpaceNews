"""
Шаг 3: Логика распределения новостей по категориям.

Два режима:
  1. rule_based — быстрый, работает без внешних API, на ключевых словах.
  2. openai_classify — точный, использует ChatGPT для классификации
     (опционально, требует OPENAI_API_KEY).

Приоритет: сначала пробуем OpenAI (если настроен), иначе — rule_based.
"""
import re
from typing import Optional

from app.models import CategoryEnum
from app.config import settings


# ── Ключевые слова для каждой категории ──────────────────────────

RUSSIA_KEYWORDS = [
    # Организации
    "роскосмос", "ракета-носитель", "байконур", "восточный", "пластун",
    "капустин яр", "плесецк", "центер управления", "tsniimash",
    # Техника
    "ангара", "союз", "прогресс", "фрегат", "бустер", "буран",
    "восход", "энергия", "протон", "циклон",
    # Люди и программы
    "российские космонавты", "роскосмос", "лунная программа россия",
    "орбитальная станция", "роскосмос запустил", "роскосмос宣布",
    "государственная корпорация", "космодром", "федеральный космический",
    # Гео
    "российский космос", "россия космос", "российский спутник",
]

PRIVATE_KEYWORDS = [
    # Компании
    "spacex", "blue origin", "rocket lab", "sr space", "ркц «прогресс»",
    "энергомаш", "аэрокосмическое агентство", "virgin galactic",
    "relativity space", "firefly", "авиадвигатель",
    "ilona mask", "илон маск", "elon musk",
    # Техника
    "falcon", "starship", "dragon", "crew dragon", "atlas v", "vulcan",
    "new shepard", "electron", "rutherford", "neutron",
    "киберtruck", "starlink", "констеллация",
    # Концепции
    "частная компания", "коммерческий запуск", "частный космос",
    "коммерческая космонавтика", "tourist flight", "космический турист",
    "частная ракета", "коммерческая ракета",
]

SCIENCE_KEYWORDS = [
    # Обсерватории и телескопы
    "телескоп", "webb", "уэбб", "хаббл", "hubble", "james webb",
    "jwst", "chandra", " спitzer", "radio telescope", "radio interferometer",
    # Объекты
    "экзопланета", "exoplanet", "черная дыра", "black hole",
    "галактика", "galaxy", "nebula", "туманность", "пульсар", "квазар",
    "asteroid", "астероид", "комета", "meteorite", "метеорит",
    # Миссии и исследования
    "mars rover", "марсоход", "perseverance", "curiosity", "ingenuity",
    "juno", "юнона", "cassini", "voyager", "вояджер", "new horizons",
    "lunar", "лунный", "mars mission", "mission to mars",
    # Наука
    "учёные", "ученые", "исследование", "открытие", "научное открытие",
    "астрофизик", "космология", "астрономия", "neutrino", "нейтрино",
    "dark matter", "тёмная материя", "тёмная энергия", "dark energy",
    "gravitational waves", "гравитационные волны",
]


def rule_based_classify(
    title: str,
    summary: str = "",
    default_category: Optional[CategoryEnum] = None,
) -> CategoryEnum:
    """
    Классификация по ключевым словам.
    Считаем количество совпадений для каждой категории.
    Если совпадений нет — возвращаем default_category или SCIENCE.
    """
    text = f"{title} {summary}".lower()

    scores = {
        CategoryEnum.RUSSIA: 0,
        CategoryEnum.PRIVATE: 0,
        CategoryEnum.SCIENCE: 0,
    }

    for kw in RUSSIA_KEYWORDS:
        if kw.lower() in text:
            scores[CategoryEnum.RUSSIA] += 1

    for kw in PRIVATE_KEYWORDS:
        if kw.lower() in text:
            scores[CategoryEnum.PRIVATE] += 1

    for kw in SCIENCE_KEYWORDS:
        if kw.lower() in text:
            scores[CategoryEnum.SCIENCE] += 1

    # Ищем максимальный счёт
    max_score = max(scores.values())

    if max_score == 0:
        # Нет совпадений — fallback на категорию источника
        return default_category or CategoryEnum.SCIENCE

    # Если есть равные максимальные — приоритет: RUSSIA > PRIVATE > SCIENCE
    for cat in [CategoryEnum.RUSSIA, CategoryEnum.PRIVATE, CategoryEnum.SCIENCE]:
        if scores[cat] == max_score:
            return cat

    return default_category or CategoryEnum.SCIENCE


# ── OpenAI классификация (опционально) ──────────────────────────

async def openai_classify(
    title: str,
    summary: str = "",
    default_category: Optional[CategoryEnum] = None,
) -> Optional[CategoryEnum]:
    """
    Классификация с помощью ChatGPT.
    Возвращает None, если API не настроен — тогда fallback на rule_based.
    """
    if not settings.OPENAI_API_KEY:
        return None

    try:
        from openai import AsyncOpenAI

        client_kwargs = {"api_key": settings.OPENAI_API_KEY}
        if settings.OPENAI_BASE_URL:
            client_kwargs["base_url"] = settings.OPENAI_BASE_URL
        client = AsyncOpenAI(**client_kwargs)

        prompt = f"""Определи категорию этой новости о космосе.
Ответь ТОЛЬКО одним словом: russia, science или private.

Категории:
- russia: государственная космонавтика России (Роскосмос, Байконур, Восточный, Ангара, Союз)
- private: частная космонавтика (SpaceX, Rocket Lab, Blue Origin, SR Space, коммерческие запуски)
- science: наука (астрофизика, телескопы, исследования планет, открытия)

Заголовок: {title}
Описание: {summary}

Категория:"""

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=10,
            temperature=0,
        )

        answer = response.choices[0].message.content.strip().lower()

        mapping = {
            "russia": CategoryEnum.RUSSIA,
            "science": CategoryEnum.SCIENCE,
            "private": CategoryEnum.PRIVATE,
        }

        return mapping.get(answer, default_category or CategoryEnum.SCIENCE)

    except Exception as e:
        print(f"[OpenAI] Ошибка классификации: {e}")
        return None


# ── Единая точка входа ──────────────────────────────────────────

async def classify_article(
    title: str,
    summary: str = "",
    default_category: Optional[CategoryEnum] = None,
) -> CategoryEnum:
    """
    Главная функция классификации.
    Пробует OpenAI → fallback rule_based.
    """
    if settings.OPENAI_API_KEY:
        result = await openai_classify(title, summary, default_category)
        if result is not None:
            return result

    return rule_based_classify(title, summary, default_category)


# ── Функция суммаризации (рерайт) ───────────────────────────────

async def summarize_article(title: str, body: str) -> Optional[str]:
    """
    Переписывает текст новости в короткую сводку 2-3 абзаца (опционально).
    Возвращает None, если OpenAI не настроен.
    """
    if not settings.OPENAI_API_KEY:
        return None

    try:
        from openai import AsyncOpenAI

        client_kwargs = {"api_key": settings.OPENAI_API_KEY}
        if settings.OPENAI_BASE_URL:
            client_kwargs["base_url"] = settings.OPENAI_BASE_URL
        client = AsyncOpenAI(**client_kwargs)

        prompt = f"""Перепиши эту новость о космосе как короткую информационную сводку.
2-3 абзаца, информативно, без воды. Не выдумывай факты.
В конце упомяни: «Читайте оригинал по ссылке.»

Заголовок: {title}
Текст: {body[:2000]}

Сводка:"""

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.3,
        )

        return response.choices[0].message.content.strip()

    except Exception as e:
        print(f"[OpenAI] Ошибка суммаризации: {e}")
        return None