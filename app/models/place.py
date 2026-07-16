"""
=========================================================
Модель объекта городской инфраструктуры

Назначение:
Хранение нормализованных сведений о ресторане,
кафе, достопримечательности или другом объекте.

Проект:
Business Trip Guide
=========================================================
"""

from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class Place:
    """
    Объект городской инфраструктуры.

    Атрибуты:
        osm_id:
            Идентификатор объекта OpenStreetMap.

        osm_type:
            Тип объекта: node, way или relation.

        name:
            Название объекта.

        category:
            Категория объекта.

        latitude:
            Географическая широта.

        longitude:
            Географическая долгота.

        address:
            Подготовленная строка адреса.

        cuisine:
            Тип кухни, если указан в OSM.

        opening_hours:
            Режим работы, если указан.

        website:
            Сайт объекта, если указан.

        phone:
            Телефон объекта, если указан.

        distance_meters:
            Расстояние от центра поиска в метрах.
    """

    osm_id: int
    osm_type: str
    name: str
    category: str
    latitude: float
    longitude: float
    address: str | None = None
    cuisine: str | None = None
    opening_hours: str | None = None
    website: str | None = None
    phone: str | None = None
    distance_meters: int | None = None