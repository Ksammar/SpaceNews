"""
Тесты классификатора новостей SpaceNews.

Проверяем rule-based классификатор на наборе тестовых заголовков.
"""
from app.classifier import rule_based_classify
from app.models import CategoryEnum


def test_classify_russia():
    """Заголовки на русском языке с упоминанием Роскосмоса."""
    result = rule_based_classify("Роскосмос запустил ракету-носитель «Союз» с космодрома Байконур")
    assert result == CategoryEnum.RUSSIA


def test_classify_science():
    """Заголовки на научную тематику."""
    result = rule_based_classify("Телескоп James Webb обнаружил новую экзопланету")
    assert result == CategoryEnum.SCIENCE


def test_classify_private():
    """Заголовки про частную космонавтику."""
    result = rule_based_classify("SpaceX успешно запустила Falcon 9 со спутниками Starlink")
    assert result == CategoryEnum.PRIVATE


def test_classify_private_elon_musk():
    """Заголовки с упоминанием Илона Маска."""
    result = rule_based_classify("Elon Musk рассказал о планах Starship на Марс")
    assert result == CategoryEnum.PRIVATE


def test_classify_fallback_to_default():
    """Если нет совпадений — возвращаем default_category."""
    result = rule_based_classify("Сегодня хорошая погода", "", CategoryEnum.RUSSIA)
    assert result == CategoryEnum.RUSSIA


def test_classify_fallback_to_science():
    """Если нет совпадений и нет default — SCIENCE."""
    result = rule_based_classify("Случайная строка без ключевых слов")
    assert result == CategoryEnum.SCIENCE


def test_classify_with_summary_context():
    """Проверка, что summary тоже участвует в классификации."""
    result = rule_based_classify(
        "Заголовок без ключевых слов",
        "SpaceX Blue Origin частная космонавтика коммерческий запуск",
    )
    assert result == CategoryEnum.PRIVATE


def test_classify_priority_russia():
    """При равном количестве совпадений приоритет: RUSSIA > PRIVATE > SCIENCE."""
    # Слова, которые попадают и в RUSSIA и в PRIVATE
    result = rule_based_classify("роскосмос spacex")
    assert result == CategoryEnum.RUSSIA


def test_classify_case_insensitive():
    """Регистронезависимость."""
    result = rule_based_classify("РОСКОСМОС ЗАПУСТИЛ РАКЕТУ")
    assert result == CategoryEnum.RUSSIA


def test_classify_empty_title():
    """Пустой заголовок."""
    result = rule_based_classify("")
    assert result == CategoryEnum.SCIENCE