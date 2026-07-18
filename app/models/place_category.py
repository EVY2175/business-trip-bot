"""
=========================================================
Конфигурация категорий городского поиска

Назначение:
Хранение параметров отображения и поиска для ресторанов,
объектов культуры и поездок за пределы города.

Проект:
Business Trip Guide
=========================================================
"""

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class PlaceCategoryConfig:
    """Настройки одной категории объектов."""

    key: str
    title: str
    loading_text: str
    empty_text: str
    error_text: str
    radius_meters: int
    offset_state_key: str
    first_callback: str
    more_callback: str


PLACE_CATEGORIES: Final[
    dict[str, PlaceCategoryConfig]
] = {
    "food": PlaceCategoryConfig(
        key="food",
        title="🍽 Рестораны и кафе рядом",
        loading_text="🍽 Ищу рестораны и кафе рядом...",
        empty_text="Рестораны и кафе поблизости не найдены.",
        error_text=(
            "⚠️ Сейчас не удалось получить список "
            "ресторанов и кафе.\n\n"
            "Попробуйте повторить запрос немного позже."
        ),
        radius_meters=3000,
        offset_state_key="food_places_offset",
        first_callback="show_food_places",
        more_callback="show_more_food_places",
    ),
    "sightseeing": PlaceCategoryConfig(
        key="sightseeing",
        title="🏛 Главное рядом",
        loading_text="🏛 Ищу интересные места рядом...",
        empty_text="Интересные места поблизости не найдены.",
        error_text=(
            "⚠️ Сейчас не удалось получить список "
            "интересных мест."
        ),
        radius_meters=7000,
        offset_state_key="sightseeing_offset",
        first_callback="show_category:sightseeing",
        more_callback="show_more_category:sightseeing",
    ),
    "museum": PlaceCategoryConfig(
        key="museum",
        title="🖼 Музеи и галереи",
        loading_text="🖼 Ищу музеи и галереи...",
        empty_text="Музеи и галереи поблизости не найдены.",
        error_text="⚠️ Не удалось получить список музеев.",
        radius_meters=10000,
        offset_state_key="museum_offset",
        first_callback="show_category:museum",
        more_callback="show_more_category:museum",
    ),
    "theatre": PlaceCategoryConfig(
        key="theatre",
        title="🎭 Театры и культурные центры",
        loading_text="🎭 Ищу театры и культурные центры...",
        empty_text="Театры поблизости не найдены.",
        error_text="⚠️ Не удалось получить список театров.",
        radius_meters=12000,
        offset_state_key="theatre_offset",
        first_callback="show_category:theatre",
        more_callback="show_more_category:theatre",
    ),
    "cinema": PlaceCategoryConfig(
        key="cinema",
        title="🎬 Кинотеатры",
        loading_text="🎬 Ищу кинотеатры...",
        empty_text="Кинотеатры поблизости не найдены.",
        error_text="⚠️ Не удалось получить список кинотеатров.",
        radius_meters=12000,
        offset_state_key="cinema_offset",
        first_callback="show_category:cinema",
        more_callback="show_more_category:cinema",
    ),
    "historic": PlaceCategoryConfig(
        key="historic",
        title="🏰 Исторические места",
        loading_text="🏰 Ищу исторические места...",
        empty_text="Исторические места поблизости не найдены.",
        error_text=(
            "⚠️ Не удалось получить список "
            "исторических мест."
        ),
        radius_meters=15000,
        offset_state_key="historic_offset",
        first_callback="show_category:historic",
        more_callback="show_more_category:historic",
    ),
    "park": PlaceCategoryConfig(
        key="park",
        title="🌳 Парки и прогулочные зоны",
        loading_text="🌳 Ищу парки и прогулочные зоны...",
        empty_text="Парки поблизости не найдены.",
        error_text="⚠️ Не удалось получить список парков.",
        radius_meters=15000,
        offset_state_key="park_offset",
        first_callback="show_category:park",
        more_callback="show_more_category:park",
    ),
    "arts": PlaceCategoryConfig(
        key="arts",
        title="🎨 Культурные центры и библиотеки",
        loading_text="🎨 Ищу культурные пространства...",
        empty_text="Культурные пространства не найдены.",
        error_text=(
            "⚠️ Не удалось получить список "
            "культурных пространств."
        ),
        radius_meters=12000,
        offset_state_key="arts_offset",
        first_callback="show_category:arts",
        more_callback="show_more_category:arts",
    ),
    "day_trip": PlaceCategoryConfig(
        key="day_trip",
        title="🚗 Если задержаться на 2 дня",
        loading_text=(
            "🚗 Ищу интересные места в пригороде "
            "и области..."
        ),
        empty_text=(
            "Подходящие места для поездки "
            "за город не найдены."
        ),
        error_text=(
            "⚠️ Не удалось получить варианты "
            "для поездки за город."
        ),
        radius_meters=150000,
        offset_state_key="day_trip_offset",
        first_callback="show_category:day_trip",
        more_callback="show_more_category:day_trip",
    ),
}


def get_place_category(
    key: str,
) -> PlaceCategoryConfig:
    """Возвращает конфигурацию категории."""

    try:
        return PLACE_CATEGORIES[key]
    except KeyError as error:
        raise ValueError(
            f"Неизвестная категория мест: {key}"
        ) from error
