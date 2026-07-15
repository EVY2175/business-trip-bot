"""
=========================================================
Сервис геокодирования населённых пунктов

Назначение:
Преобразование необработанных ответов Nominatim
во внутренние модели CityLocation.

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


class GeocoderError(Exception):
    """
    Базовая ошибка сервиса геокодирования.
    """


class GeocoderNetworkError(GeocoderError):
    """
    Ошибка подключения к геокодирующему API.
    """


class GeocoderResponseError(GeocoderError):
    """
    Ошибка обработки ответа геокодирующего API.
    """


class NominatimGeocoder:
    """
    Сервис геокодирования через Nominatim.

    HTTP-запросы выполняет NominatimClient.
    Данный класс только проверяет и преобразует данные.
    """

    # Типы объектов, которые считаются населёнными пунктами.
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
        """
        Создаёт сервис с готовым HTTP-клиентом.
        """

        self._client = client

    async def search_city(
        self,
        query: str,
        country_code: str | None = None,
        limit: int = 10,
    ) -> list[CityLocation]:
        """
        Выполняет поиск населённых пунктов по всему миру.

        Ограничение по стране применяется только тогда,
        когда country_code передан явно.
        """

        normalized_query = query.strip()

        if len(normalized_query) < 2:
            raise ValueError(
                "Название города должно содержать "
                "минимум два символа."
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
            location = self._parse_location(
                item=item,
                fallback_name=normalized_query,
            )

            if location is not None:
                locations.append(location)

        return locations

    @classmethod
    def _parse_location(
        cls,
        item: dict[str, Any],
        fallback_name: str,
    ) -> CityLocation | None:
        """
        Преобразует один ответ Nominatim в CityLocation.

        Точки интереса, улицы, здания, магазины и салоны
        отбрасываются.
        """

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

            country = str(
                address.get("country")
                or ""
            )

            country_code = str(
                address.get("country_code")
                or ""
            ).upper()

            # Nominatim использует разные поля для регионов
            # в зависимости от страны и структуры адреса.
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