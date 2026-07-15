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


# Перечисляем публичные компоненты пакета app.clients.
__all__ = [
    "NominatimClient",
    "NominatimClientError",
    "NominatimNetworkError",
    "NominatimResponseError",
]