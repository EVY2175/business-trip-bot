"""
=========================================================
Ручная проверка TripService

Назначение:
Проверка международного поиска города, выбора результата
и создания черновика командировки без запуска Telegram-бота.

Проект:
Business Trip Guide
=========================================================
"""

import asyncio
import os
from datetime import datetime
from app.services.city_search_service import CitySearchService
from dotenv import load_dotenv

from app.clients.nominatim_client import NominatimClient
from app.services.geocoder import (
    GeocoderError,
    NominatimGeocoder,
)
from app.services.city_search_service import (
    CityAmbiguousError,
    CityNotFoundError,
    CitySearchService,
)
from app.services.trip_service import TripService


# Загружаем настройки из файла .env.
load_dotenv()


async def main() -> None:
    """
    Выполняет ручную проверку TripService.

    Этапы:
        1. Создаёт HTTP-клиент Nominatim.
        2. Передаёт клиент в сервис геокодирования.
        3. Создаёт TripService.
        4. Ищет город.
        5. Создаёт черновик командировки.
        6. Выводит итоговую сводку.
    """

    # Создаём HTTP-клиент Nominatim.
    #
    # Клиент отвечает только за сетевой запрос
    # и возврат необработанных данных API.
    nominatim_client = NominatimClient(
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

    # Создаём сервис геокодирования.
    #
    # Он преобразует ответ Nominatim
    # во внутренние модели CityLocation.
    geocoder = NominatimGeocoder(
        client=nominatim_client,
    )

    # Создаём сервис командировок.
    #
    # Именно он выполняет ранжирование,
    # нечёткое сравнение и проверку неоднозначности.
    # Создаём сервис поиска городов.
    city_search_service = CitySearchService(
        geocoder=geocoder,
    )

    # Создаём сервис командировок.
    trip_service = TripService(
        city_search_service=city_search_service,
    )

    try:
        # Ищем город через слой бизнес-логики.
        city = await trip_service.find_city(
            "Санкт Петербург, США"

        )

        # Создаём проверенный черновик командировки.
        #
        # TripService поддерживает datetime
        # и самостоятельно преобразует его в date.
        trip = trip_service.create_trip_draft(
            city=city,
            start_date=datetime(2026, 7, 17),
            end_date=datetime(2026, 7, 19),
        )

    except CityAmbiguousError as error:
        # Если найдено несколько равнозначных городов,
        # выводим все варианты для ручной проверки.
        print(
            f"Найдено несколько вариантов "
            f"для запроса «{error.query}»:"
        )

        for number, candidate in enumerate(
            error.candidates,
            start=1,
        ):
            print(
                f"{number}. "
                f"{candidate.selection_label()}"
            )

        return

    except CityNotFoundError as error:
        # Подходящий населённый пункт не найден.
        print(f"Город не найден: {error}")
        return

    except GeocoderError as error:
        # Произошла ошибка внешнего геокодирующего сервиса.
        print(f"Ошибка геокодирования: {error}")
        return

    # Выводим готовое описание командировки.
    print(
        trip_service.format_trip_summary(trip)
    )


if __name__ == "__main__":
    # Запускаем асинхронную проверку.
    asyncio.run(main())