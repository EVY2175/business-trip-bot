"""
=========================================================
Локализация данных OpenStreetMap

Назначение:
Преобразование технических тегов OpenStreetMap
в понятный русскоязычный текст.

Модуль локализует:
• названия объектов;
• типы кухни;
• режим работы;
• отдельные популярные бренды.

Проект:
Business Trip Guide
=========================================================
"""

import re
from typing import Any


# Русские названия популярных международных брендов.
# Словарь можно постепенно расширять без изменения сервисов.
BRAND_TRANSLATIONS: dict[str, str] = {
    "cinnabon": "Синнабон",
    "burger king": "Бургер Кинг",
    "kfc": "КФС",
    "subway": "Сабвей",
    "starbucks": "Старбакс",
    "cofix": "Кофикс",
    "dodopizza": "Додо Пицца",
    "dodo pizza": "Додо Пицца",
    "papa john's": "Папа Джонс",
    "papa johns": "Папа Джонс",
    "domino's pizza": "Доминос Пицца",
    "dominos pizza": "Доминос Пицца",
}


# Переводы распространённых значений тега cuisine.
CUISINE_TRANSLATIONS: dict[str, str] = {
    "african": "Африканская",
    "american": "Американская",
    "arab": "Арабская",
    "asian": "Азиатская",
    "bakery": "Выпечка",
    "barbecue": "Барбекю",
    "bbq": "Барбекю",
    "burger": "Бургеры",
    "cake": "Торты и десерты",
    "chicken": "Блюда из курицы",
    "chinese": "Китайская",
    "coffee_shop": "Кофейня",
    "crepe": "Блины",
    "dessert": "Десерты",
    "donut": "Пончики",
    "european": "Европейская",
    "fish": "Рыбные блюда",
    "french": "Французская",
    "georgian": "Грузинская",
    "german": "Немецкая",
    "greek": "Греческая",
    "ice_cream": "Мороженое",
    "indian": "Индийская",
    "international": "Международная",
    "italian": "Итальянская",
    "japanese": "Японская",
    "kebab": "Кебаб",
    "korean": "Корейская",
    "local": "Местная",
    "mediterranean": "Средиземноморская",
    "mexican": "Мексиканская",
    "noodle": "Лапша",
    "pancake": "Блины",
    "pastry": "Выпечка",
    "pizza": "Пицца",
    "regional": "Региональная",
    "russian": "Русская",
    "sandwich": "Сэндвичи",
    "seafood": "Морепродукты",
    "steak": "Стейки",
    "steak_house": "Стейк-хаус",
    "sushi": "Суши",
    "thai": "Тайская",
    "turkish": "Турецкая",
    "ukrainian": "Украинская",
    "uzbek": "Узбекская",
    "vegan": "Веганская",
    "vegetarian": "Вегетарианская",
    "vietnamese": "Вьетнамская",
}


# Сокращения дней недели в формате OpenStreetMap.
WEEKDAY_TRANSLATIONS: dict[str, str] = {
    "Mo": "Пн",
    "Tu": "Вт",
    "We": "Ср",
    "Th": "Чт",
    "Fr": "Пт",
    "Sa": "Сб",
    "Su": "Вс",
    "PH": "праздничные дни",
}


# Таблица простой транслитерации латиницы.
# Она применяется только тогда, когда русское название
# отсутствует и объект записан исключительно латиницей.
TRANSLITERATION_TABLE: dict[str, str] = {
    "a": "а",
    "b": "б",
    "c": "к",
    "d": "д",
    "e": "е",
    "f": "ф",
    "g": "г",
    "h": "х",
    "i": "и",
    "j": "дж",
    "k": "к",
    "l": "л",
    "m": "м",
    "n": "н",
    "o": "о",
    "p": "п",
    "q": "к",
    "r": "р",
    "s": "с",
    "t": "т",
    "u": "у",
    "v": "в",
    "w": "в",
    "x": "кс",
    "y": "й",
    "z": "з",
}


def _normalize_text(
    value: Any,
) -> str | None:
    """
    Преобразует значение в непустую строку.
    """

    if value is None:
        return None

    normalized = str(value).strip()

    return normalized or None


def _contains_cyrillic(text: str) -> bool:
    """
    Проверяет наличие кириллических символов.
    """

    return bool(
        re.search(r"[А-Яа-яЁё]", text)
    )


def _contains_latin(text: str) -> bool:
    """
    Проверяет наличие латинских символов.
    """

    return bool(
        re.search(r"[A-Za-z]", text)
    )


def transliterate_to_russian(
    text: str,
) -> str:
    """
    Выполняет простую транслитерацию латинского названия.

    Брендовые названия сначала обрабатываются отдельным
    словарём, поэтому этот метод служит запасным вариантом.
    """

    result: list[str] = []

    for character in text:
        lower_character = character.lower()
        replacement = TRANSLITERATION_TABLE.get(
            lower_character
        )

        if replacement is None:
            result.append(character)
            continue

        if character.isupper():
            replacement = (
                replacement[0].upper()
                + replacement[1:]
            )

        result.append(replacement)

    return "".join(result)


def localize_place_name(
    tags: dict[str, Any],
) -> str | None:
    """
    Возвращает русское название объекта.

    Приоритет:
    1. name:ru;
    2. официальное русское название;
    3. словарь известных брендов;
    4. транслитерация;
    5. исходное название.
    """

    russian_name = _normalize_text(
        tags.get("name:ru")
    )

    if russian_name:
        return russian_name

    official_russian_name = _normalize_text(
        tags.get("official_name:ru")
    )

    if official_russian_name:
        return official_russian_name

    original_name = _normalize_text(
        tags.get("name")
        or tags.get("brand")
    )

    if original_name is None:
        return None

    brand_translation = BRAND_TRANSLATIONS.get(
        original_name.casefold()
    )

    if brand_translation:
        return brand_translation

    if (
        _contains_latin(original_name)
        and not _contains_cyrillic(original_name)
    ):
        return transliterate_to_russian(
            original_name
        )

    return original_name


def localize_cuisine(
    value: Any,
) -> str | None:
    """
    Переводит перечень кухонь на русский язык.

    Пример:
        italian;pizza → Итальянская, пицца
    """

    normalized = _normalize_text(value)

    if normalized is None:
        return None

    raw_parts = re.split(
        r"[;,]",
        normalized,
    )

    translated_parts: list[str] = []

    for raw_part in raw_parts:
        cuisine_key = raw_part.strip().lower()

        if not cuisine_key:
            continue

        translated = CUISINE_TRANSLATIONS.get(
            cuisine_key
        )

        if translated is None:
            translated = cuisine_key.replace(
                "_",
                " ",
            ).capitalize()

        if translated not in translated_parts:
            translated_parts.append(translated)

    if not translated_parts:
        return None

    return ", ".join(translated_parts)


def localize_opening_hours(
    value: Any,
) -> str | None:
    """
    Локализует базовый формат режима работы OSM.

    Примеры:
        Mo-Fr 08:00-18:00
        Пн–Пт 08:00–18:00

        24/7
        Круглосуточно
    """

    normalized = _normalize_text(value)

    if normalized is None:
        return None

    if normalized == "24/7":
        return "Круглосуточно"

    localized = normalized

    # Сначала заменяем диапазоны дней недели.
    for english_day, russian_day in (
        WEEKDAY_TRANSLATIONS.items()
    ):
        localized = re.sub(
            rf"\b{english_day}\b",
            russian_day,
            localized,
        )

    # Типографически улучшаем диапазоны времени и дней.
    localized = re.sub(
        r"(?<=\d)-(?=\d)",
        "–",
        localized,
    )
    localized = re.sub(
        r"(?<=[А-Яа-я])-"
        r"(?=[А-Яа-я])",
        "–",
        localized,
    )

    # Часто используемые служебные значения OSM.
    localized = localized.replace(
        "off",
        "выходной",
    )
    localized = localized.replace(
        "sunrise-sunset",
        "от рассвета до заката",
    )

    return localized
