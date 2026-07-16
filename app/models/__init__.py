"""
=========================================================
Публичный интерфейс моделей приложения

Проект:
Business Trip Guide
=========================================================
"""

from app.models.location import CityLocation
from app.models.trip import TripDraft


__all__ = [
    "CityLocation",
    "TripDraft",
    "Place",
]
from app.models.place import Place