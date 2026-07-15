"""
=========================================================
Модель командировки

Назначение:
Хранение черновика командировки как единого объекта,
а не набора разрозненных значений FSM.

Проект:
Business Trip Guide
=========================================================
"""

from dataclasses import dataclass
from datetime import date
from typing import Any

from app.models.location import CityLocation


@dataclass(slots=True, frozen=True)
class TripDraft:
    """
    Черновик командировки.

    Содержит выбранный населённый пункт и даты поездки.
    Позднее модель будет расширена отелем, транспортом,
    встречами, бюджетом и другими параметрами.
    """

    city: CityLocation
    start_date: date | None = None
    end_date: date | None = None

    def to_dict(self) -> dict[str, Any]:
        """
        Преобразует командировку в словарь для хранения в FSM.
        """

        return {
            "city": self.city.to_dict(),
            "start_date": (
                self.start_date.isoformat()
                if self.start_date
                else None
            ),
            "end_date": (
                self.end_date.isoformat()
                if self.end_date
                else None
            ),
        }

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "TripDraft":
        """
        Восстанавливает командировку из словаря FSM.
        """

        start_date_value = data.get("start_date")
        end_date_value = data.get("end_date")

        return cls(
            city=CityLocation.from_dict(data["city"]),
            start_date=(
                date.fromisoformat(start_date_value)
                if start_date_value
                else None
            ),
            end_date=(
                date.fromisoformat(end_date_value)
                if end_date_value
                else None
            ),
        )
    