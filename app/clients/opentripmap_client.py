"""
=========================================================
HTTP-клиент OpenTripMap API

Назначение:
Получение туристических объектов для категории
«Если задержаться на 2 дня».

Проект:
Business Trip Guide
=========================================================
"""

from typing import Any

import aiohttp
from aiohttp_socks import ProxyConnector


class OpenTripMapClientError(Exception):
    """Базовая ошибка клиента OpenTripMap."""


class OpenTripMapNetworkError(OpenTripMapClientError):
    """Ошибка подключения к OpenTripMap."""


class OpenTripMapResponseError(OpenTripMapClientError):
    """Ошибка HTTP-ответа или структуры данных."""


class OpenTripMapApiKeyError(OpenTripMapClientError):
    """API-ключ отсутствует или отклонён сервисом."""


class OpenTripMapClient:
    """Асинхронный клиент OpenTripMap API."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.opentripmap.com/0.1",
        language: str = "ru",
        proxy_url: str | None = None,
        timeout_seconds: int = 30,
    ) -> None:
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._language = language.strip() or "ru"
        self._proxy_url = proxy_url
        self._timeout = aiohttp.ClientTimeout(
            total=timeout_seconds,
        )

    @property
    def is_configured(self) -> bool:
        """Показывает, задан ли API-ключ."""

        return bool(self._api_key)

    def _create_connector(self) -> aiohttp.BaseConnector:
        """Создаёт обычный или прокси-коннектор."""

        if self._proxy_url:
            return ProxyConnector.from_url(
                self._proxy_url
            )

        return aiohttp.TCPConnector()

    async def find_places_by_radius(
        self,
        latitude: float,
        longitude: float,
        radius_meters: int = 150000,
        limit: int = 50,
        minimum_rating: int = 2,
    ) -> list[dict[str, Any]]:
        """
        Возвращает туристические объекты вокруг координат.

        rate=2 отсекает значительную часть малозначимых
        объектов. Сервис всё равно дополнительно ранжирует
        результаты по типу, рейтингу и расстоянию.
        """

        if not self.is_configured:
            raise OpenTripMapApiKeyError(
                "API-ключ OpenTripMap не настроен."
            )

        if not 1 <= limit <= 500:
            raise ValueError(
                "Лимит OpenTripMap должен быть от 1 до 500."
            )

        url = (
            f"{self._base_url}/{self._language}/places/radius"
        )
        params = {
            "radius": radius_meters,
            "lon": longitude,
            "lat": latitude,
            "rate": minimum_rating,
            "limit": limit,
            "format": "json",
            "apikey": self._api_key,
        }

        connector = self._create_connector()

        try:
            async with aiohttp.ClientSession(
                connector=connector,
                timeout=self._timeout,
            ) as session:
                async with session.get(
                    url,
                    params=params,
                    headers={
                        "Accept": "application/json",
                        "User-Agent": (
                            "BusinessTripGuideBot/0.7"
                        ),
                    },
                ) as response:
                    response_text = await response.text()

                    if response.status in {401, 403}:
                        raise OpenTripMapApiKeyError(
                            "OpenTripMap отклонил API-ключ."
                        )

                    if response.status != 200:
                        raise OpenTripMapResponseError(
                            "OpenTripMap вернул HTTP-ошибку "
                            f"{response.status}: "
                            f"{response_text[:300]}"
                        )

                    try:
                        payload: Any = await response.json()
                    except (
                        aiohttp.ContentTypeError,
                        ValueError,
                    ) as error:
                        raise OpenTripMapResponseError(
                            "OpenTripMap вернул не JSON."
                        ) from error

        except (
            OpenTripMapApiKeyError,
            OpenTripMapResponseError,
        ):
            raise

        except (
            aiohttp.ClientError,
            TimeoutError,
            OSError,
        ) as error:
            raise OpenTripMapNetworkError(
                "Не удалось подключиться к OpenTripMap: "
                f"{error}"
            ) from error

        if not isinstance(payload, list):
            raise OpenTripMapResponseError(
                "OpenTripMap вернул неожиданный формат данных."
            )

        return [
            item
            for item in payload
            if isinstance(item, dict)
        ]
