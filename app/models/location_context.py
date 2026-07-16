"""
=========================================================
Модели контекста местоположения

Назначение:
Хранение точки пребывания пользователя и итоговой точки,
относительно которой выполняется поиск рекомендаций.

Проект:
Business Trip Guide
=========================================================
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StayLocation:
    """
    Адрес, гостиница, офис или место встречи пользователя.
    """

    name: str
    display_name: str
    latitude: float
    longitude: float
    location_type: str
    osm_id: int
    osm_type: str


@dataclass(frozen=True, slots=True)
class SearchPoint:
    """
    Итоговая точка, относительно которой ищутся объекты.
    """

    latitude: float
    longitude: float
    title: str
    source: str

    @property
    def is_stay_location(self) -> bool:
        """
        Возвращает True, когда используется адрес пребывания.
        """

        return self.source == "stay_location"
