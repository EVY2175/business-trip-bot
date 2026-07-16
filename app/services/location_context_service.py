"""
=========================================================
Сервис контекста местоположения

Назначение:
Выбор координат для поиска рекомендаций: адрес пребывания
имеет приоритет, иначе используется центр города.

Проект:
Business Trip Guide
=========================================================
"""

from collections.abc import Mapping
from typing import Any

from app.models.location_context import SearchPoint


class LocationContextError(Exception):
    """
    Данные командировки не позволяют определить точку поиска.
    """


class LocationContextService:
    """
    Определяет единую точку поиска для городских рекомендаций.
    """

    @staticmethod
    def get_search_point(
        trip_data: Mapping[str, Any],
    ) -> SearchPoint:
        """
        Возвращает адрес пребывания или центр города.
        """

        stay_latitude = trip_data.get("stay_latitude")
        stay_longitude = trip_data.get("stay_longitude")

        if stay_latitude is not None and stay_longitude is not None:
            return SearchPoint(
                latitude=float(stay_latitude),
                longitude=float(stay_longitude),
                title=str(
                    trip_data.get("stay_name")
                    or trip_data.get("stay_display_name")
                    or "указанного места"
                ),
                source="stay_location",
            )

        city_latitude = trip_data.get("latitude")
        city_longitude = trip_data.get("longitude")

        if city_latitude is None or city_longitude is None:
            raise LocationContextError(
                "В данных командировки отсутствуют координаты города."
            )

        return SearchPoint(
            latitude=float(city_latitude),
            longitude=float(city_longitude),
            title=str(
                trip_data.get("city")
                or trip_data.get("city_display_name")
                or "центра города"
            ),
            source="city_center",
        )

    @staticmethod
    def build_explanation(search_point: SearchPoint) -> str:
        """
        Формирует пояснение для пользователя.
        """

        if search_point.is_stay_location:
            return (
                "📍 Рекомендации построены относительно места: "
                f"{search_point.title}."
            )

        return (
            "📍 Адрес пребывания пока не указан. "
            "Рекомендации построены относительно центра города.\n"
            "Чтобы уточнить поиск, нажмите «Изменить место поиска» "
            "и укажите гостиницу, офис или место встречи."
        )
