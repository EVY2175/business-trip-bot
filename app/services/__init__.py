"""
=========================================================
Пакет бизнес-сервисов приложения

Назначение:
Модуль объединяет публичные классы, модели и исключения
сервисного слоя проекта Business Trip Guide.

Другие части приложения могут импортировать сервисы
не из конкретных файлов, а напрямую из пакета:

    from app.services import TripService
    from app.services import OpenMeteoWeatherService

Проект:
Business Trip Guide
=========================================================
"""

# Импортируем сущности сервиса командировок.
from app.services.trip_service import (
    CityNotFoundError,
    InvalidTripDatesError,
    TripDraft,
    TripService,
    TripServiceError,
)

# Импортируем сущности погодного сервиса.
from app.services.weather import (
    DailyWeather,
    ForecastUnavailableError,
    OpenMeteoWeatherService,
    WeatherNetworkError,
    WeatherResponseError,
    WeatherServiceError,
)


# Явно указываем публичный интерфейс пакета.
# Только перечисленные ниже имена считаются частью
# внешнего API модуля app.services.
__all__ = [
    # Сервис командировок.
    "CityNotFoundError",
    "InvalidTripDatesError",
    "TripDraft",
    "TripService",
    "TripServiceError",

    # Погодный сервис.
    "DailyWeather",
    "ForecastUnavailableError",
    "OpenMeteoWeatherService",
    "WeatherNetworkError",
    "WeatherResponseError",
    "WeatherServiceError",
]