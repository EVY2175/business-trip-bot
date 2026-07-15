"""
=========================================================
Пакет клиентов внешних API

Назначение:
Публичный интерфейс HTTP-клиентов приложения.

Проект:
Business Trip Guide
=========================================================
"""

from app.clients.nominatim_client import (
    NominatimClient,
    NominatimClientError,
    NominatimNetworkError,
    NominatimResponseError,
)
from app.clients.open_meteo_client import (
    OpenMeteoClient,
    OpenMeteoClientError,
    OpenMeteoNetworkError,
    OpenMeteoResponseError,
)

# Перечисляем публичные компоненты пакета app.clients.
__all__ = [
    "NominatimClient",
    "NominatimClientError",
    "NominatimNetworkError",
    "NominatimResponseError",
    "OpenMeteoClient",
    "OpenMeteoClientError",
    "OpenMeteoNetworkError",
    "OpenMeteoResponseError",

]