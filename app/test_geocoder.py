"""Ручная проверка сервиса геокодирования."""

import asyncio
import os

from dotenv import load_dotenv

from app.services.geocoder import (
    GeocoderError,
    NominatimGeocoder,
)


# Загружаем настройки из локального файла .env.
load_dotenv()


async def main() -> None:
    """Ищет Нижний Новгород и выводит найденные варианты."""

    # Читаем сетевые параметры из переменных окружения.
    base_url = os.getenv(
        "NOMINATIM_BASE_URL",
        "https://nominatim.openstreetmap.org",
    )
    user_agent = os.getenv(
        "NOMINATIM_USER_AGENT",
        "BusinessTripGuideBot/0.1",
    )
    proxy_url = os.getenv("PROXY_URL")

    # Создаём экземпляр геокодера.
    geocoder = NominatimGeocoder(
        base_url=base_url,
        user_agent=user_agent,
        proxy_url=proxy_url,
    )

    try:
        # Выполняем тестовый поиск.
        locations = await geocoder.search_city(
            query="Нижний Новгород",
            country_code="ru",
        )

    except GeocoderError as error:
        print(f"Ошибка геокодирования: {error}")
        return

    if not locations:
        print("Город не найден.")
        return

    # Выводим все варианты, которые вернул Nominatim.
    for number, location in enumerate(locations, start=1):
        print(f"\nВариант {number}")
        print(f"Название: {location.name}")
        print(f"Полное название: {location.display_name}")
        print(f"Широта: {location.latitude}")
        print(f"Долгота: {location.longitude}")
        print(f"Тип: {location.location_type}")
        print(f"OSM ID: {location.osm_id}")


if __name__ == "__main__":
    # Запускаем асинхронную тестовую функцию.
    asyncio.run(main())