"""
=========================================================
Ручная проверка OverpassClient

Назначение:
Поиск ресторанов, кафе и точек быстрого питания
рядом с центром Нижнего Новгорода.

Проект:
Business Trip Guide
=========================================================
"""

import asyncio
import os

from dotenv import load_dotenv

from app.clients.overpass_client import (
    OverpassClient,
    OverpassClientError,
)


load_dotenv()


async def main() -> None:
    """
    Выполняет тестовый запрос к Overpass API
    и выводит первые найденные объекты.
    """

    client = OverpassClient(
        base_url=os.getenv(
            "OVERPASS_BASE_URL",
            "https://overpass-api.de/api/interpreter",
        ),
        proxy_url=os.getenv("PROXY_URL"),
    )

    try:
        payload = await client.find_food_places(
            latitude=56.3269,
            longitude=44.0065,
            radius_meters=3000,
            limit=30,
        )

    except OverpassClientError as error:
        print(f"Ошибка Overpass API: {error}")
        return

    elements = payload["elements"]

    print(
        f"Найдено объектов: {len(elements)}\n"
    )

    for element in elements[:10]:
        tags = element.get("tags", {})

        name = tags.get(
            "name",
            "Без названия",
        )
        category = tags.get(
            "amenity",
            "неизвестно",
        )
        cuisine = tags.get(
            "cuisine",
            "не указана",
        )

        latitude = element.get("lat")
        longitude = element.get("lon")

        # Для way и relation координаты лежат в center.
        center = element.get("center", {})

        if latitude is None:
            latitude = center.get("lat")

        if longitude is None:
            longitude = center.get("lon")

        print(
            f"Название: {name}\n"
            f"Категория: {category}\n"
            f"Кухня: {cuisine}\n"
            f"Координаты: {latitude}, {longitude}\n"
        )


if __name__ == "__main__":
    asyncio.run(main())