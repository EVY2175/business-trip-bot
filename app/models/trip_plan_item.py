"""
=========================================================
Модель элемента плана поездки

Назначение:
Хранение выбранного пользователем ресторана,
достопримечательности или другого места.

Проект:
Business Trip Guide
=========================================================
"""

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class TripPlanItem:
    """
    Один объект, добавленный в план поездки.
    """

    osm_id: int
    osm_type: str
    name: str
    category: str
    latitude: float
    longitude: float
    source_category: str
    address: str | None = None
    distance_meters: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """
        Преобразует объект в словарь для FSM-хранилища.
        """

        return asdict(self)

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "TripPlanItem":
        """
        Восстанавливает объект из FSM-хранилища.
        """

        return cls(
            osm_id=int(data["osm_id"]),
            osm_type=str(data["osm_type"]),
            name=str(data["name"]),
            category=str(data["category"]),
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
            source_category=str(data["source_category"]),
            address=(
                str(data["address"])
                if data.get("address")
                else None
            ),
            distance_meters=(
                int(data["distance_meters"])
                if data.get("distance_meters") is not None
                else None
            ),
        )
