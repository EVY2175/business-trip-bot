"""
=========================================================
Модель географического объекта

Назначение:
Хранение нормализованных сведений о населённом пункте,
полученном из внешнего геокодирующего сервиса.

Проект:
Business Trip Guide
=========================================================
"""

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(slots=True, frozen=True)
class CityLocation:
    """
    Нормализованные сведения о населённом пункте.

    Модель не зависит от Telegram, Nominatim или других API.
    Она используется внутри бизнес-логики приложения.
    """

    # Краткое название населённого пункта.
    name: str

    # Полное название с регионом и страной.
    display_name: str

    # Название страны.
    country: str

    # Двухбуквенный код страны, например RU или US.
    country_code: str

    # Регион, область, штат или иной административный субъект.
    region: str

    # Географические координаты.
    latitude: float
    longitude: float

    # Тип населённого пункта: city, town, village и т. д.
    location_type: str

    # Идентификаторы объекта OpenStreetMap.
    osm_id: int
    osm_type: str

    def to_dict(self) -> dict[str, Any]:
        """
        Преобразует объект в словарь.

        Словарь можно безопасно хранить в FSM,
        Redis или передавать между слоями приложения.
        """

        return asdict(self)

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
    ) -> "CityLocation":
        """
        Восстанавливает объект CityLocation из словаря.
        """

        return cls(
            name=str(data["name"]),
            display_name=str(data["display_name"]),
            country=str(data.get("country", "")),
            country_code=str(data.get("country_code", "")),
            region=str(data.get("region", "")),
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
            location_type=str(data["location_type"]),
            osm_id=int(data["osm_id"]),
            osm_type=str(data["osm_type"]),
        )

    def selection_label(self) -> str:
        """
        Формирует короткую подпись для кнопки выбора города.

        Telegram ограничивает длину текста кнопки,
        поэтому используем только город, регион и страну.
        """

        parts = [self.name]

        if self.region:
            parts.append(self.region)

        if self.country:
            parts.append(self.country)

        return ", ".join(parts)
    