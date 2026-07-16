"""
=========================================================
HTTP-клиент Overpass API

Назначение:
Выполнение запросов к Overpass API для получения
объектов OpenStreetMap рядом с заданными координатами.

Клиент:
• формирует Overpass QL-запрос;
• поддерживает SOCKS5-прокси;
• проверяет HTTP-ответ;
• возвращает необработанный JSON.

Клиент не преобразует объекты в модели Place
и не содержит бизнес-логику ресторанов.

Проект:
Business Trip Guide
=========================================================
"""

from typing import Any

import aiohttp
from aiohttp_socks import ProxyConnector


class OverpassClientError(Exception):
    """
    Базовая ошибка HTTP-клиента Overpass API.
    """


class OverpassNetworkError(OverpassClientError):
    """
    Ошибка подключения к Overpass API.
    """


class OverpassResponseError(OverpassClientError):
    """
    Ошибка HTTP-ответа или формата данных Overpass API.
    """


class OverpassClient:
    """
    Асинхронный HTTP-клиент Overpass API.

    Отвечает только за сетевое взаимодействие.

    Не отвечает за:
        • преобразование JSON в модели Place;
        • расчёт расстояний;
        • фильтрацию ресторанов;
        • сортировку результатов;
        • формирование сообщений Telegram.
    """

    def __init__(
        self,
        base_url: str,
        proxy_url: str | None = None,
        timeout_seconds: int = 60,
    ) -> None:
        """
        Создаёт HTTP-клиент Overpass API.

        Аргументы:
            base_url:
                Адрес Overpass API interpreter.

            proxy_url:
                Необязательный адрес SOCKS5-прокси.

            timeout_seconds:
                Максимальное время ожидания ответа.
        """

        # Удаляем завершающий слеш для единообразного URL.
        self._base_url = base_url.rstrip("/")

        # Сохраняем адрес прокси.
        self._proxy_url = proxy_url

        # Overpass может выполнять запрос дольше,
        # чем обычные REST API, поэтому используем
        # увеличенный тайм-аут.
        self._timeout = aiohttp.ClientTimeout(
            total=timeout_seconds,
        )

    def _create_connector(
        self,
    ) -> aiohttp.BaseConnector:
        """
        Создаёт сетевой коннектор.

        При наличии PROXY_URL используется SOCKS5-прокси.
        Иначе запрос выполняется напрямую.
        """

        if self._proxy_url:
            return ProxyConnector.from_url(
                self._proxy_url,
            )

        return aiohttp.TCPConnector()

    async def execute_query(
        self,
        query: str,
    ) -> dict[str, Any]:
        """
        Выполняет произвольный запрос Overpass QL.

        Аргументы:
            query:
                Строка запроса на языке Overpass QL.

        Возвращает:
            JSON-ответ API в виде словаря.

        Исключения:
            ValueError:
                Если передан пустой запрос.

            OverpassNetworkError:
                При сетевой ошибке или тайм-ауте.

            OverpassResponseError:
                При ошибочном HTTP-ответе
                или некорректном JSON.
        """

        normalized_query = query.strip()

        if not normalized_query:
            raise ValueError(
                "Запрос Overpass QL не может быть пустым."
            )

        connector = self._create_connector()

        try:
            async with aiohttp.ClientSession(
                connector=connector,
                timeout=self._timeout,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "BusinessTripGuideBot/0.4",
                },
            ) as session:
                # Overpass API принимает запрос
                # в POST-параметре с именем data.
                async with session.post(
                    self._base_url,
                    data={
                        "data": normalized_query,
                    },
                ) as response:
                    if response.status != 200:
                        response_text = await response.text()

                        raise OverpassResponseError(
                            "Overpass API вернул HTTP-ошибку "
                            f"{response.status}: "
                            f"{response_text[:500]}"
                        )

                    try:
                        payload: Any = await response.json()

                    except (
                        aiohttp.ContentTypeError,
                        ValueError,
                    ) as error:
                        response_text = await response.text()

                        raise OverpassResponseError(
                            "Overpass API вернул некорректный "
                            f"JSON: {response_text[:500]}"
                        ) from error

        except OverpassResponseError:
            # Собственные ошибки передаём без изменения.
            raise

        except (
            aiohttp.ClientError,
            TimeoutError,
            OSError,
        ) as error:
            raise OverpassNetworkError(
                "Не удалось подключиться к Overpass API: "
                f"{error}"
            ) from error

        if not isinstance(payload, dict):
            raise OverpassResponseError(
                "Overpass API вернул данные "
                "в неожиданном формате."
            )

        elements = payload.get("elements")

        if not isinstance(elements, list):
            raise OverpassResponseError(
                "В ответе Overpass API отсутствует "
                "список элементов."
            )

        return payload

    async def find_food_places(
        self,
        latitude: float,
        longitude: float,
        radius_meters: int = 5000,
        limit: int = 100,
    ) -> dict[str, Any]:
        """
        Ищет рестораны, кафе и точки быстрого питания.

        Аргументы:
            latitude:
                Широта центра поиска.

            longitude:
                Долгота центра поиска.

            radius_meters:
                Радиус поиска в метрах.

            limit:
                Максимальное количество элементов,
                которое будет запрошено у Overpass.

        Возвращает:
            Необработанный JSON Overpass API.
        """

        if not -90 <= latitude <= 90:
            raise ValueError(
                "Широта должна находиться "
                "в диапазоне от -90 до 90."
            )

        if not -180 <= longitude <= 180:
            raise ValueError(
                "Долгота должна находиться "
                "в диапазоне от -180 до 180."
            )

        if not 100 <= radius_meters <= 50_000:
            raise ValueError(
                "Радиус поиска должен находиться "
                "в диапазоне от 100 до 50000 метров."
            )

        if not 1 <= limit <= 500:
            raise ValueError(
                "Лимит результатов должен находиться "
                "в диапазоне от 1 до 500."
            )

        # Ищем node, way и relation.
        #
        # Для way и relation используем out center,
        # чтобы API вернул центральные координаты объекта.
        query = f"""
[out:json][timeout:40];
(
    node
        ["amenity"~"^(restaurant|cafe|fast_food)$"]
        (around:{radius_meters},{latitude},{longitude});

    way
        ["amenity"~"^(restaurant|cafe|fast_food)$"]
        (around:{radius_meters},{latitude},{longitude});

    relation
        ["amenity"~"^(restaurant|cafe|fast_food)$"]
        (around:{radius_meters},{latitude},{longitude});
);
out center tags {limit};
"""

        return await self.execute_query(query)
    