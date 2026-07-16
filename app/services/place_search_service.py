"""
=========================================================
Универсальный сервис поиска городских объектов

Назначение:
Преобразование данных Overpass API во внутренние модели
Place, проверка координат, расчёт расстояния, удаление
дубликатов и сортировка результатов.

Сервис не зависит от Telegram и не формирует сообщения
для пользователя.

Проект:
Business Trip Guide
=========================================================
"""

from math import asin, cos, radians, sin, sqrt
from typing import Any

from app.clients.overpass_client import (
    OverpassClient,
    OverpassNetworkError,
    OverpassResponseError,
)
from app.models.place import Place


class PlaceSearchServiceError(Exception):
    """Базовая ошибка сервиса поиска городских объектов."""


class PlaceSearchNetworkError(PlaceSearchServiceError):
    """Ошибка подключения к источнику данных."""


class PlaceSearchResponseError(PlaceSearchServiceError):
    """Ошибка или неожиданный формат ответа источника."""


class PlacesNotFoundError(PlaceSearchServiceError):
    """Подходящие объекты не найдены."""


class PlaceSearchService:
    """Универсальный сервис поиска городских объектов."""

    _EARTH_RADIUS_METERS = 6_371_000

    def __init__(self, client: OverpassClient) -> None:
        self._client = client

    @classmethod
    def _calculate_distance(
        cls,
        start_latitude: float,
        start_longitude: float,
        end_latitude: float,
        end_longitude: float,
    ) -> int:
        """Рассчитывает расстояние по прямой в метрах."""

        start_latitude_rad = radians(start_latitude)
        end_latitude_rad = radians(end_latitude)
        latitude_delta = radians(end_latitude - start_latitude)
        longitude_delta = radians(end_longitude - start_longitude)

        haversine_value = (
            sin(latitude_delta / 2) ** 2
            + cos(start_latitude_rad)
            * cos(end_latitude_rad)
            * sin(longitude_delta / 2) ** 2
        )

        angular_distance = 2 * asin(sqrt(haversine_value))

        return round(cls._EARTH_RADIUS_METERS * angular_distance)

    @staticmethod
    def _extract_coordinates(
        element: dict[str, Any],
    ) -> tuple[float, float] | None:
        """Извлекает координаты node, way или relation."""

        latitude = element.get("lat")
        longitude = element.get("lon")

        if latitude is None or longitude is None:
            center = element.get("center")

            if isinstance(center, dict):
                latitude = center.get("lat")
                longitude = center.get("lon")

        try:
            parsed_latitude = float(latitude)
            parsed_longitude = float(longitude)
        except (TypeError, ValueError):
            return None

        if not -90 <= parsed_latitude <= 90:
            return None

        if not -180 <= parsed_longitude <= 180:
            return None

        return parsed_latitude, parsed_longitude

    @staticmethod
    def _build_address(tags: dict[str, Any]) -> str | None:
        """Формирует адрес из тегов OpenStreetMap."""

        street = tags.get("addr:street")
        house_number = tags.get("addr:housenumber")
        city = tags.get("addr:city")
        postcode = tags.get("addr:postcode")

        address_parts: list[str] = []

        if street:
            street_text = str(street).strip()

            if house_number:
                street_text = f"{street_text}, {str(house_number).strip()}"

            address_parts.append(street_text)
        elif house_number:
            address_parts.append(str(house_number).strip())

        if city:
            address_parts.append(str(city).strip())

        if postcode:
            address_parts.append(str(postcode).strip())

        prepared_parts = [part for part in address_parts if part]

        return ", ".join(prepared_parts) if prepared_parts else None

    @staticmethod
    def _normalize_optional_text(value: Any) -> str | None:
        """Преобразует необязательное значение в строку."""

        if value is None:
            return None

        normalized = str(value).strip()
        return normalized or None

    @classmethod
    def _normalize_cuisine(cls, value: Any) -> str | None:
        """Подготавливает список кухонь для отображения."""

        normalized = cls._normalize_optional_text(value)

        if normalized is None:
            return None

        parts = [
            part.strip()
            for part in normalized.replace(";", ",").split(",")
            if part.strip()
        ]

        return ", ".join(parts) if parts else None

    @staticmethod
    def _category_name(amenity: str) -> str:
        """Преобразует технический тег OSM в русскую категорию."""

        categories = {
            "restaurant": "ресторан",
            "cafe": "кафе",
            "fast_food": "быстрое питание",
            "bar": "бар",
            "pub": "паб",
        }

        return categories.get(amenity, amenity)

    @classmethod
    def _parse_place(
        cls,
        element: dict[str, Any],
        origin_latitude: float,
        origin_longitude: float,
    ) -> Place | None:
        """Преобразует элемент Overpass в модель Place."""

        tags = element.get("tags")

        if not isinstance(tags, dict):
            return None

        name = cls._normalize_optional_text(tags.get("name"))

        if name is None:
            return None

        coordinates = cls._extract_coordinates(element)

        if coordinates is None:
            return None

        latitude, longitude = coordinates

        try:
            osm_id = int(element.get("id"))
        except (TypeError, ValueError):
            return None

        element_type = element.get("type")

        if element_type not in {"node", "way", "relation"}:
            return None

        amenity = cls._normalize_optional_text(tags.get("amenity"))

        if amenity is None:
            return None

        phone = (
            cls._normalize_optional_text(tags.get("phone"))
            or cls._normalize_optional_text(tags.get("contact:phone"))
        )
        website = (
            cls._normalize_optional_text(tags.get("website"))
            or cls._normalize_optional_text(tags.get("contact:website"))
        )

        distance_meters = cls._calculate_distance(
            start_latitude=origin_latitude,
            start_longitude=origin_longitude,
            end_latitude=latitude,
            end_longitude=longitude,
        )

        return Place(
            osm_id=osm_id,
            osm_type=element_type,
            name=name,
            category=cls._category_name(amenity),
            latitude=latitude,
            longitude=longitude,
            address=cls._build_address(tags),
            cuisine=cls._normalize_cuisine(tags.get("cuisine")),
            opening_hours=cls._normalize_optional_text(
                tags.get("opening_hours")
            ),
            website=website,
            phone=phone,
            distance_meters=distance_meters,
        )

    @staticmethod
    def _remove_duplicates(places: list[Place]) -> list[Place]:
        """Удаляет дубли по OSM ID и названию с координатами."""

        unique_places: list[Place] = []
        seen_osm_keys: set[tuple[str, int]] = set()
        seen_content_keys: set[tuple[str, float, float]] = set()

        for place in places:
            osm_key = (place.osm_type, place.osm_id)
            content_key = (
                place.name.casefold().strip(),
                round(place.latitude, 5),
                round(place.longitude, 5),
            )

            if osm_key in seen_osm_keys or content_key in seen_content_keys:
                continue

            seen_osm_keys.add(osm_key)
            seen_content_keys.add(content_key)
            unique_places.append(place)

        return unique_places

    async def find_food_places(
        self,
        latitude: float,
        longitude: float,
        radius_meters: int = 3000,
        limit: int = 20,
    ) -> list[Place]:
        """Ищет рестораны, кафе и точки быстрого питания."""

        if not 1 <= limit <= 100:
            raise ValueError(
                "Лимит результатов должен находиться в диапазоне от 1 до 100."
            )

        overpass_limit = min(max(limit * 5, 50), 500)

        try:
            payload = await self._client.find_food_places(
                latitude=latitude,
                longitude=longitude,
                radius_meters=radius_meters,
                limit=overpass_limit,
            )
        except OverpassNetworkError as error:
            raise PlaceSearchNetworkError(str(error)) from error
        except OverpassResponseError as error:
            raise PlaceSearchResponseError(str(error)) from error

        elements = payload.get("elements")

        if not isinstance(elements, list):
            raise PlaceSearchResponseError(
                "В ответе отсутствует список объектов."
            )

        places: list[Place] = []

        for element in elements:
            if not isinstance(element, dict):
                continue

            place = self._parse_place(
                element=element,
                origin_latitude=latitude,
                origin_longitude=longitude,
            )

            if place is not None:
                places.append(place)

        unique_places = self._remove_duplicates(places)
        unique_places.sort(
            key=lambda place: (
                place.distance_meters
                if place.distance_meters is not None
                else float("inf"),
                place.name.casefold(),
            )
        )

        result = unique_places[:limit]

        if not result:
            raise PlacesNotFoundError(
                "Рестораны и кафе поблизости не найдены."
            )

        return result
