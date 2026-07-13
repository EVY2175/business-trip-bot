"""
=========================================================
Ручная проверка TripService

Назначение:
Проверка поиска города и создания черновика командировки
без запуска Telegram-бота.

Проект:
Business Trip Guide
=========================================================
"""

import asyncio
import os
from datetime import datetime

from dotenv import load_dotenv

from app.services.geocoder import GeocoderError, NominatimGeocoder
from app.services.trip_service import (
    CityNotFoundError,
    TripService,
)


# Загружаем настройки из файла .env.
load_dotenv()


async def main() -> None:
    """
    Выполняет ручную проверку TripService.
    """

    # Создаём настроенный клиент геокодирования.
    geocoder = NominatimGeocoder(
        base_url=os.getenv(
            "NOMINATIM_BASE_URL",
            "https://nominatim.openstreetmap.org",
        ),
        user_agent=os.getenv(
            "NOMINATIM_USER_AGENT",
            "BusinessTripGuideBot/0.1",
        ),
        proxy_url=os.getenv("PROXY_URL"),
    )

    # Передаём геокодер в сервис через конструктор.
    trip_service = TripService(geocoder=geocoder)

    try:
        # Ищем город через слой бизнес-логики.
        city = await trip_service.find_city(
            "Нижний Новгород"
        )

        # Создаём проверенный черновик командировки.
        trip = trip_service.create_trip_draft(
            city=city,
            start_date=datetime(2026, 7, 17),
            end_date=datetime(2026, 7, 19),
        )

    except CityNotFoundError as error:
        print(f"Город не найден: {error}")
        return

    except GeocoderError as error:
        print(f"Ошибка геокодирования: {error}")
        return

    # Выводим готовое описание командировки.
    print(trip_service.format_trip_summary(trip))


if __name__ == "__main__":
    # Запускаем асинхронную проверку.
    asyncio.run(main())