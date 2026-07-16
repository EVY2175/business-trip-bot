"""
=========================================================
Ручная проверка PlaceSearchService

Назначение:
Поиск ресторанов и кафе рядом с центром
Нижнего Новгорода и вывод готовых объектов Place.

Проект:
Business Trip Guide
=========================================================
"""

import asyncio
import os

from dotenv import load_dotenv

from app.clients.overpass_client import OverpassClient
from app.services.place_search_service import (
    PlaceSearchService,
    PlaceSearchServiceError,
)


# Загружаем настройки из файла .env.
load_dotenv()


async def main() -> None:
    """
    Выполняет тестовый поиск заведений питания.
    """

    # Создаём HTTP-клиент Overpass API.
    client = OverpassClient(
        base_url=os.getenv(
            "OVERPASS_BASE_URL",
            "https://overpass-api.de/api/interpreter",
        ),
        proxy_url=os.getenv("PROXY_URL"),
    )

    # Передаём клиент сервису поиска мест.
    service = PlaceSearchService(
        client=client,
    )

    try:
        places = await service.find_food_places(
            latitude=56.3269,
            longitude=44.0065,
            radius_meters=3000,
            limit=10,
        )

    except PlaceSearchServiceError as error:
        print(f"Ошибка поиска мест: {error}")
        return

    print(f"Найдено объектов: {len(places)}\n")

    for number, place in enumerate(
        places,
        start=1,
    ):
        print(
            f"{number}. {place.name}\n"
            f"Категория: {place.category}\n"
            f"Расстояние: {place.distance_meters} м\n"
            f"Кухня: {place.cuisine or 'не указана'}\n"
            f"Адрес: {place.address or 'не указан'}\n"
            f"Режим работы: "
            f"{place.opening_hours or 'не указан'}\n"
        )


if __name__ == "__main__":
    asyncio.run(main())