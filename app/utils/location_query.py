"""
=========================================================
Парсер пользовательского запроса населённого пункта

Назначение:
Разбирает пользовательскую строку, выделяет название
города и необязательную страну, а также формирует
варианты названия для поиска в международных источниках.

Проект:
Business Trip Guide
=========================================================
"""

import re
from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class LocationQuery:
    """
    Результат разбора пользовательского запроса.

    Атрибуты:
        city_name:
            Название города без названия страны.

        country_code:
            Двухбуквенный ISO-код страны.

        search_names:
            Варианты названия города для последовательного
            поиска во внешнем геокодирующем сервисе.
    """

    city_name: str
    country_code: str | None
    search_names: tuple[str, ...]


# Поддерживаемые варианты названий стран.
_COUNTRY_ALIASES = {
    # Россия.
    "россия": "RU",
    "рф": "RU",
    "russia": "RU",

    # Соединённые Штаты Америки.
    "сша": "US",
    "usa": "US",
    "us": "US",
    "united states": "US",
    "united states of america": "US",
    "соединенные штаты": "US",
    "соединённые штаты": "US",
    "соединенные штаты америки": "US",
    "соединённые штаты америки": "US",

    # Великобритания.
    "великобритания": "GB",
    "англия": "GB",
    "uk": "GB",
    "united kingdom": "GB",

    # Франция.
    "франция": "FR",
    "france": "FR",

    # Германия.
    "германия": "DE",
    "germany": "DE",

    # Италия.
    "италия": "IT",
    "italy": "IT",

    # Испания.
    "испания": "ES",
    "spain": "ES",

    # Китай.
    "китай": "CN",
    "china": "CN",

    # Япония.
    "япония": "JP",
    "japan": "JP",

    # Казахстан.
    "казахстан": "KZ",
    "kazakhstan": "KZ",

    # Беларусь.
    "беларусь": "BY",
    "belarus": "BY",
}


# Альтернативные международные названия городов.
#
# Ключ состоит из нормализованного названия города
# и кода страны. Это исключает подмену российского
# Санкт-Петербурга американским.
_CITY_ALIASES: dict[
    tuple[str, str],
    tuple[str, ...],
] = {
    (
        "санкт петербург",
        "US",
    ): (
        "Saint Petersburg",
        "St. Petersburg",
    ),
    (
        "санкт петербург",
        "RU",
    ): (
        "Санкт-Петербург",
        "Saint Petersburg",
    ),
    (
        "нью йорк",
        "US",
    ): (
        "New York",
    ),
    (
        "лос анджелес",
        "US",
    ): (
        "Los Angeles",
    ),
    (
        "пекин",
        "CN",
    ): (
        "Beijing",
    ),
    (
        "мюнхен",
        "DE",
    ): (
        "München",
        "Munich",
    ),
}


def _normalize_text(text: str) -> str:
    """
    Нормализует строку для сравнения со справочниками.
    """

    normalized = text.casefold().replace("ё", "е")

    # Дефисы, тире и запятые заменяем пробелами.
    normalized = re.sub(
        r"[-‐-‒–—―,]+",
        " ",
        normalized,
    )

    # Несколько пробелов заменяем одним.
    return re.sub(
        r"\s+",
        " ",
        normalized,
    ).strip()


def _find_country_suffix(
    text: str,
) -> tuple[str, str | None]:
    """
    Отделяет название страны в конце строки.

    Сначала проверяет длинные названия стран, затем короткие.
    Это позволяет корректно распознать, например,
    «Соединённые Штаты Америки».
    """

    normalized_text = _normalize_text(text)

    # Сначала проверяем наиболее длинные псевдонимы.
    sorted_aliases = sorted(
        _COUNTRY_ALIASES,
        key=len,
        reverse=True,
    )

    for alias in sorted_aliases:
        if normalized_text == alias:
            # Строка содержит только страну, без города.
            return "", _COUNTRY_ALIASES[alias]

        suffix = f" {alias}"

        if normalized_text.endswith(suffix):
            city_name = normalized_text[
                : -len(suffix)
            ].strip()

            return city_name, _COUNTRY_ALIASES[alias]

    return normalized_text, None


def _build_search_names(
    city_name: str,
    country_code: str | None,
) -> tuple[str, ...]:
    """
    Формирует уникальные варианты названия города.
    """

    search_names: list[str] = [city_name]

    if country_code:
        alias_key = (
            _normalize_text(city_name),
            country_code.upper(),
        )

        search_names.extend(
            _CITY_ALIASES.get(alias_key, ())
        )

    # Удаляем повторения с сохранением исходного порядка.
    unique_names: list[str] = []
    seen_names: set[str] = set()

    for name in search_names:
        normalized_name = _normalize_text(name)

        if not normalized_name:
            continue

        if normalized_name in seen_names:
            continue

        seen_names.add(normalized_name)
        unique_names.append(name.strip())

    return tuple(unique_names)


def parse_location_query(
    text: str,
) -> LocationQuery:
    """
    Разбирает пользовательский запрос.

    Поддерживаемые примеры:
        Москва
        Москва, Россия
        Санкт Петербург США
        Санкт Петербург, США
        Saint Petersburg USA
        London UK
    """

    # Убираем лишние пробелы, сохраняя написание города.
    cleaned_text = re.sub(
        r"\s+",
        " ",
        text.strip(),
    )

    if not cleaned_text:
        return LocationQuery(
            city_name="",
            country_code=None,
            search_names=(),
        )

    city_name, country_code = _find_country_suffix(
        cleaned_text
    )

    # Для отображения пользователю первая буква и исходная
    # пунктуация не критичны: геокодер вернёт официальное имя.
    search_names = _build_search_names(
        city_name=city_name,
        country_code=country_code,
    )

    return LocationQuery(
        city_name=city_name,
        country_code=country_code,
        search_names=search_names,
    )