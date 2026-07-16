"""
=========================================================
HTTP-клиент Nominatim

Назначение:
Сетевое взаимодействие с геокодирующим API Nominatim.
Клиент поддерживает поиск городов и произвольных адресов.

Проект:
Business Trip Guide
=========================================================
"""

from typing import Any

import aiohttp
from aiohttp_socks import ProxyConnector


class NominatimClientError(Exception):
    """Базовая ошибка HTTP-клиента Nominatim."""


class NominatimNetworkError(NominatimClientError):
    """Ошибка подключения к серверу Nominatim."""


class NominatimResponseError(NominatimClientError):
    """Ошибка HTTP-ответа или формата данных."""


class NominatimClient:
    """
    Асинхронный HTTP-клиент Nominatim.

    Клиент отвечает только за HTTP-запросы и возвращает
    необработанные словари API. Преобразование в модели
    выполняется сервисным слоем.
    """

    def __init__(
        self,
        base_url: str,
        user_agent: str,
        proxy_url: str | None = None,
        timeout_seconds: int = 20,
    ) -> None:
        """Создаёт настроенный клиент Nominatim."""

        self._base_url = base_url.rstrip("/")
        self._user_agent = user_agent
        self._proxy_url = proxy_url
        self._timeout = aiohttp.ClientTimeout(
            total=timeout_seconds,
        )

    def _create_connector(self) -> aiohttp.BaseConnector:
        """Создаёт SOCKS5- или обычный TCP-коннектор."""

        if self._proxy_url:
            return ProxyConnector.from_url(
                self._proxy_url,
            )

        return aiohttp.TCPConnector()

    async def _request_search(
        self,
        params: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Выполняет общий запрос к Search API."""

        headers = {
            "User-Agent": self._user_agent,
            "Accept": "application/json",
        }

        connector = self._create_connector()

        try:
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
                        raise NominatimResponseError(
                            "Nominatim вернул HTTP-ошибку "
                            f"{response.status}: "
                            f"{response_text[:300]}"
                        )

                    payload: Any = await response.json()

        except NominatimResponseError:
            raise

        except (
            aiohttp.ClientError,
            TimeoutError,
            OSError,
        ) as error:
            raise NominatimNetworkError(
                "Не удалось подключиться к Nominatim: "
                f"{error}"
            ) from error

        if not isinstance(payload, list):
            raise NominatimResponseError(
                "Nominatim вернул данные в неожиданном формате."
            )

        return [
            item
            for item in payload
            if isinstance(item, dict)
        ]

    async def search(
        self,
        query: str,
        country_code: str | None = None,
        limit: int = 5,
        language: str = "ru",
    ) -> list[dict[str, Any]]:
        """Ищет только населённые пункты."""

        normalized_query = query.strip()

        if not normalized_query:
            raise ValueError(
                "Поисковый запрос не может быть пустым."
            )

        params: dict[str, Any] = {
            "q": normalized_query,
            "format": "jsonv2",
            "addressdetails": 1,
            "limit": max(1, min(limit, 10)),
            "accept-language": language,
            "featureType": "settlement",
        }

        if country_code:
            params["countrycodes"] = country_code.lower()

        return await self._request_search(params)

    async def search_place(
        self,
        query: str,
        country_code: str | None = None,
        limit: int = 5,
        language: str = "ru",
    ) -> list[dict[str, Any]]:
        """
        Ищет адрес, гостиницу, организацию или место встречи.

        В отличие от search(), этот метод намеренно не задаёт
        featureType=settlement, поэтому Nominatim может вернуть
        здания, улицы и точки интереса.
        """

        normalized_query = query.strip()

        if len(normalized_query) < 3:
            raise ValueError(
                "Адрес или название места должно содержать "
                "минимум три символа."
            )

        params: dict[str, Any] = {
            "q": normalized_query,
            "format": "jsonv2",
            "addressdetails": 1,
            "limit": max(1, min(limit, 10)),
            "accept-language": language,
        }

        if country_code:
            params["countrycodes"] = country_code.lower()

        return await self._request_search(params)
