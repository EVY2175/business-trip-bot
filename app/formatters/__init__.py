"""
=========================================================
Публичный интерфейс форматтеров приложения

Проект:
Business Trip Guide
=========================================================
"""

from app.formatters.weather_formatter import (
    build_weather_recommendations,
    format_weather_forecast,
)


__all__ = [
    "build_weather_recommendations",
    "format_weather_forecast",
]