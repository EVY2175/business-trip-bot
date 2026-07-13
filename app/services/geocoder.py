"""Сервис геокодирования городов через OpenStreetMap Nominatim."""

from dataclasses import dataclass
from typing import Any

import aiohttp
from aiohttp_socks import ProxyConnector


@dataclass(slots=True, frozen=True)
class CityLocation:
    """Нормализованные сведения о найденном городе."""

    # Название населённого пункта в том виде, как его вернул источник.
    name: str

    # Полное отображаемое название, включая регион и страну.
    display_name: str

    # Географическая широта.
    latitude: float

    # Географическая долгота.
    longitude: float

    # Тип населённого пункта: city, town, village и т. п.
    location_type: str

    # Внешний идентификатор объекта OpenStreetMap.
    osm_id: int

    # Тип объекта OpenStreetMap: node, way или relation.
    osm_type: str


class GeocoderError(Exception):
    """Базовая ошибка сервиса геокодирования."""


class GeocoderNetworkError(GeocoderError):
    """Ошибка подключения к Nominatim."""


class GeocoderResponseError(GeocoderError):
    """Ошибка или неожиданный ответ Nominatim."""


class NominatimGeocoder:
    """Асинхронный клиент геокодирования через Nominatim."""

    def __init__(
        self,
        base_url: str,
        user_agent: str,
        proxy_url: str | None = None,
        timeout_seconds: int = 20,
    ) -> None:
        """Сохраняет параметры подключения к сервису."""

        # Убираем завершающий слеш, чтобы корректно формировать URL.
        self._base_url = base_url.rstrip("/")

        # User-Agent идентифицирует наше приложение для Nominatim.
        self._user_agent = user_agent

        # Прокси используется на локальном компьютере через Hiddify.
        # На сервере значение можно оставить пустым.
        self._proxy_url = proxy_url

        # Тайм-аут предотвращает бесконечное ожидание ответа.
        self._timeout = aiohttp.ClientTimeout(total=timeout_seconds)

    def _create_connector(self) -> aiohttp.BaseConnector:
        """Создаёт сетевой коннектор с прокси или без него."""

        if self._proxy_url:
            # ProxyConnector поддерживает SOCKS5-прокси Hiddify.
            return ProxyConnector.from_url(self._proxy_url)

        # При отсутствии прокси используется обычное HTTPS-соединение.
        return aiohttp.TCPConnector()

    async def search_city(
        self,
        query: str,
        country_code: str = "ru",
        limit: int = 5,
    ) -> list[CityLocation]:
        """Ищет населённые пункты по введённому пользователем названию."""

        # Очищаем ввод от лишних пробелов.
        normalized_query = query.strip()

        if len(normalized_query) < 2:
            raise ValueError(
                "Название города должно содержать минимум два символа."
            )

        # Ограничиваем количество вариантов разумным диапазоном.
        safe_limit = max(1, min(limit, 10))

        # Параметры официального Search API Nominatim.
        params = {
            "q": normalized_query,
            "format": "jsonv2",
            "addressdetails": 1,
            "limit": safe_limit,
            "countrycodes": country_code,
            "accept-language": "ru",
        }

        # Идентифицирующий заголовок обязателен при работе
        # с публичным сервером Nominatim.
        headers = {
            "User-Agent": self._user_agent,
            "Accept": "application/json",
        }

        connector = self._create_connector()

        try:
            # Создаём отдельную HTTP-сессию для выполнения запроса.
            async with aiohttp.ClientSession(
                connector=connector,
                timeout=self._timeout,
                headers=headers,
            ) as session:
                async with session.get(
                    f"{self._base_url}/search",
                    params=params,
                ) as response:
                    if response.status != 200:
                        response_text = await response.text()

                        raise GeocoderResponseError(
                            "Nominatim вернул ошибку "
                            f"{response.status}: {response_text[:300]}"
                        )

                    payload: Any = await response.json()

        except GeocoderResponseError:
            # Наши собственные ошибки передаём выше без изменения.
            raise

        except (
            aiohttp.ClientError,
            TimeoutError,
            OSError,
        ) as error:
            raise GeocoderNetworkError(
                f"Не удалось подключиться к Nominatim: {error}"
            ) from error

        if not isinstance(payload, list):
            raise GeocoderResponseError(
                "Nominatim вернул данные в неожиданном формате."
            )

        locations: list[CityLocation] = []

        for item in payload:
            # Пропускаем повреждённые или неполные элементы ответа.
            if not isinstance(item, dict):
                continue

            try:
                address = item.get("address") or {}

                # В разных объектах название населённого пункта
                # может находиться в разных полях.
                name = (
                    address.get("city")
                    or address.get("town")
                    or address.get("village")
                    or address.get("municipality")
                    or item.get("name")
                    or normalized_query
                )

                location = CityLocation(
                    name=str(name),
                    display_name=str(item["display_name"]),
                    latitude=float(item["lat"]),
                    longitude=float(item["lon"]),
                    location_type=str(
                        item.get("addresstype")
                        or item.get("type")
                        or "unknown"
                    ),
                    osm_id=int(item["osm_id"]),
                    osm_type=str(item["osm_type"]),
                )

            except (
                KeyError,
                TypeError,
                ValueError,
            ):
                # Один некорректный объект не должен ломать весь поиск.
                continue

            locations.append(location)

        return locations