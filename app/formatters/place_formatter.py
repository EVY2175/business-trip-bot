"""
=========================================================
Универсальное форматирование городских объектов

Назначение:
Преобразование списка моделей Place в готовый текст
для отправки пользователю в Telegram.

Форматтер подходит для ресторанов, кафе, музеев,
театров, парков, аптек, гостиниц и других объектов.

Проект:
Business Trip Guide
=========================================================
"""

from collections.abc import Sequence

from app.models.place import Place


def _format_distance(distance_meters: int | None) -> str:
    """
    Форматирует расстояние до объекта.
    """

    if distance_meters is None:
        return "расстояние не указано"

    if distance_meters < 1000:
        return f"{distance_meters} м"

    distance_kilometers = distance_meters / 1000

    return (
        f"{distance_kilometers:.1f} км"
        .replace(".", ",")
    )


def _format_optional_line(
    icon: str,
    label: str,
    value: str | None,
) -> str | None:
    """
    Формирует необязательную строку.
    """

    if not value:
        return None

    return f"{icon} {label}: {value}"


def _format_place(
    place: Place,
    number: int,
) -> str:
    """
    Формирует блок одного городского объекта.
    """

    lines = [
        f"{number}. {place.name}",
        f"🏷 Категория: {place.category}",
        f"📍 Расстояние: "
        f"{_format_distance(place.distance_meters)}",
    ]

    optional_lines = [
        _format_optional_line(
            icon="🍴",
            label="Кухня",
            value=place.cuisine,
        ),
        _format_optional_line(
            icon="🏠",
            label="Адрес",
            value=place.address,
        ),
        _format_optional_line(
            icon="🕒",
            label="Режим работы",
            value=place.opening_hours,
        ),
        _format_optional_line(
            icon="☎️",
            label="Телефон",
            value=place.phone,
        ),
        _format_optional_line(
            icon="🌐",
            label="Сайт",
            value=place.website,
        ),
    ]

    lines.extend(
        line
        for line in optional_lines
        if line is not None
    )

    return "\n".join(lines)


def format_places(
    title: str,
    city_name: str,
    places: Sequence[Place],
    empty_message: str = (
        "Подходящие объекты поблизости не найдены."
    ),
) -> str:
    """
    Формирует единое сообщение со списком объектов.
    """

    if not places:
        return (
            f"{title}\n\n"
            f"📍 {city_name}\n\n"
            f"{empty_message}"
        )

    place_blocks = [
        _format_place(
            place=place,
            number=number,
        )
        for number, place in enumerate(
            places,
            start=1,
        )
    ]

    separator = "\n\n".join(place_blocks)

    return (
        f"{title}\n\n"
        f"📍 {city_name}\n\n"
        f"{separator}"
    )


def format_food_places(
    city_name: str,
    places: Sequence[Place],
) -> str:
    """
    Формирует сообщение со списком заведений питания.
    """

    return format_places(
        title="🍽 Рестораны и кафе рядом",
        city_name=city_name,
        places=places,
        empty_message=(
            "Рестораны и кафе поблизости не найдены."
        ),
    )
