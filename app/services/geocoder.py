"""
=========================================================
Сервис геокодирования

Назначение:
Преобразование ответов Nominatim во внутренние модели
городов и мест пребывания.

Проект:
Business Trip Guide
=========================================================
"""

from typing import Any

from app.clients.nominatim_client import (
    NominatimClient,
    NominatimClientError,
    NominatimNetworkError,
)
from app.models.location import CityLocation
from app.models.location_context import StayLocation


class GeocoderError(Exception):
    """Базовая ошибка сервиса геокодирования."""


class GeocoderNetworkError(GeocoderError):
    """Ошибка подключения к геокодирующему API."""


class GeocoderResponseError(GeocoderError):
    """Ошибка обработки ответа геокодирующего API."""


class PlaceNotFoundError(GeocoderError):
    """Адрес или место пребывания не найдено."""


class NominatimGeocoder:
    """Сервис преобразования результатов Nominatim."""

    _ALLOWED_LOCATION_TYPES = {
        "city",
        "town",
        "village",
        "municipality",
        "hamlet",
    }

    def __init__(
        self,
        client: NominatimClient,
    ) -> None:
        """Создаёт сервис с готовым HTTP-клиентом."""

        self._client = client

    async def search_city(
        self,
        query: str,
        country_code: str | None = None,
        limit: int = 10,
    ) -> list[CityLocation]:
        """Выполняет международный поиск населённых пунктов."""

        normalized_query = query.strip()

        if len(normalized_query) < 2:
            raise ValueError(
                "Название города должно содержать минимум два символа."
            )

        try:
            payload = await self._client.search(
                query=normalized_query,
                country_code=country_code,
                limit=limit,
                language="ru",
            )
        except NominatimNetworkError as error:
            raise GeocoderNetworkError(
                f"Не удалось подключиться к Nominatim: {error}"
            ) from error
        except NominatimClientError as error:
            raise GeocoderResponseError(
                f"Nominatim вернул некорректный ответ: {error}"
            ) from error

        locations: list[CityLocation] = []

        for item in payload:
            location = self._parse_city(
                item=item,
                fallback_name=normalized_query,
            )

            if location is not None:
                locations.append(location)

        return locations

    async def search_stay_location(
        self,
        query: str,
        city_display_name: str,
        country_code: str | None = None,
    ) -> StayLocation:
        """
        Ищет адрес, гостиницу, офис или место встречи.

        Название города добавляется к пользовательскому запросу,
        чтобы уменьшить вероятность выбора объекта в другом городе.
        """

        normalized_query = query.strip()

        if len(normalized_query) < 3:
            raise ValueError(
                "Введите минимум три символа."
            )

        full_query = f"{normalized_query}, {city_display_name}"

        try:
            payload = await self._client.search_place(
                query=full_query,
                country_code=country_code,
                limit=5,
                language="ru",
            )
        except NominatimNetworkError as error:
            raise GeocoderNetworkError(
                f"Не удалось подключиться к Nominatim: {error}"
            ) from error
        except NominatimClientError as error:
            raise GeocoderResponseError(
                f"Nominatim вернул некорректный ответ: {error}"
            ) from error

        for item in payload:
            location = self._parse_stay_location(
                item=item,
                fallback_name=normalized_query,
            )

            if location is not None:
                return location

        raise PlaceNotFoundError(
            "Адрес или место пребывания не найдено."
        )

    @classmethod
    def _parse_city(
        cls,
        item: dict[str, Any],
        fallback_name: str,
    ) -> CityLocation | None:
        """Преобразует один результат в CityLocation."""

        try:
            location_type = str(
                item.get("addresstype")
                or item.get("type")
                or ""
            ).lower()

            if location_type not in cls._ALLOWED_LOCATION_TYPES:
                return None

            address = item.get("address") or {}

            if not isinstance(address, dict):
                return None

            name = (
                item.get("name")
                or address.get("city")
                or address.get("town")
                or address.get("village")
                or address.get("municipality")
                or address.get("hamlet")
                or fallback_name
            )

            country = str(address.get("country") or "")
            country_code = str(
                address.get("country_code") or ""
            ).upper()
            region = str(
                address.get("state")
                or address.get("region")
                or address.get("state_district")
                or address.get("province")
                or address.get("county")
                or ""
            )

            return CityLocation(
                name=str(name),
                display_name=str(item["display_name"]),
                country=country,
                country_code=country_code,
                region=region,
                latitude=float(item["lat"]),
                longitude=float(item["lon"]),
                location_type=location_type,
                osm_id=int(item["osm_id"]),
                osm_type=str(item["osm_type"]),
            )
        except (
            KeyError,
            TypeError,
            ValueError,
        ):
            return None

    @staticmethod
    def _parse_stay_location(
        item: dict[str, Any],
        fallback_name: str,
    ) -> StayLocation | None:
        """Преобразует один результат в StayLocation."""

        try:
            name = str(
                item.get("name")
                or item.get("display_name")
                or fallback_name
            ).strip()

            display_name = str(item["display_name"]).strip()
            location_type = str(
                item.get("addresstype")
                or item.get("type")
                or "place"
            ).lower()

            return StayLocation(
                name=name,
                display_name=display_name,
                latitude=float(item["lat"]),
                longitude=float(item["lon"]),
                location_type=location_type,
                osm_id=int(item["osm_id"]),
                osm_type=str(item["osm_type"]),
            )
        except (
            KeyError,
            TypeError,
            ValueError,
        ):
            return None
