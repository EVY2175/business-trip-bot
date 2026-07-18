"""
=========================================================
HTTP-клиент Overpass API

Назначение:
Выполнение запросов к OpenStreetMap через Overpass API.

Клиент:
• поддерживает SOCKS5-прокси;
• проверяет HTTP-ответ;
• возвращает необработанный JSON;
• ищет заведения питания и интересные места.

Проект:
Business Trip Guide
=========================================================
"""

import asyncio
import logging
from typing import Any

import aiohttp
from aiohttp_socks import ProxyConnector


logger = logging.getLogger(__name__)


class OverpassClientError(Exception):
    """Базовая ошибка HTTP-клиента Overpass."""


class OverpassNetworkError(OverpassClientError):
    """Ошибка подключения к серверу Overpass."""


class OverpassResponseError(OverpassClientError):
    """Ошибка HTTP-ответа или формата данных."""


class OverpassClient:
    """
    Асинхронный HTTP-клиент Overpass API.

    При временной перегрузке автоматически переключается
    между несколькими публичными серверами.
    """

    _DEFAULT_FALLBACK_URLS = (
        "https://overpass-api.de/api/interpreter",
        "https://lz4.overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    )

    _RETRYABLE_HTTP_STATUSES = {
        408,
        425,
        429,
        500,
        502,
        503,
        504,
    }

    def __init__(
        self,
        base_url: str,
        proxy_url: str | None = None,
        timeout_seconds: int = 60,
        fallback_urls: list[str] | tuple[str, ...] | None = None,
        user_agent: str = "BusinessTripGuideBot/0.74.2",
    ) -> None:
        """
        Создаёт HTTP-клиент Overpass.

        Аргументы:
            base_url:
                Основной сервер из настроек приложения.

            fallback_urls:
                Дополнительные серверы. Если список не передан,
                используются встроенные публичные узлы.

            timeout_seconds:
                Максимальное время одного запроса к одному серверу.
        """

        configured_urls = [
            base_url,
            *(
                fallback_urls
                if fallback_urls is not None
                else self._DEFAULT_FALLBACK_URLS
            ),
        ]

        # Удаляем пустые значения и дубликаты, сохраняя порядок.
        self._base_urls: list[str] = []

        for url in configured_urls:
            normalized_url = str(url).strip().rstrip("/")

            if (
                normalized_url
                and normalized_url not in self._base_urls
            ):
                self._base_urls.append(normalized_url)

        if not self._base_urls:
            raise ValueError(
                "Не указан ни один сервер Overpass API."
            )

        self._proxy_url = proxy_url
        self._timeout = aiohttp.ClientTimeout(
            total=max(int(timeout_seconds), 10),
        )
        self._user_agent = user_agent.strip() or (
            "BusinessTripGuideBot/0.74.2"
        )

    def _create_connector(self) -> aiohttp.BaseConnector:
        """Создаёт сетевой коннектор."""

        if self._proxy_url:
            return ProxyConnector.from_url(
                self._proxy_url
            )

        return aiohttp.TCPConnector()

    @staticmethod
    def _short_error_text(value: str) -> str:
        """
        Очищает HTML/XML-тело ошибки для технического журнала.
        """

        compact = " ".join(value.split())
        return compact[:180]

    async def _request_server(
        self,
        session: aiohttp.ClientSession,
        base_url: str,
        query: str,
    ) -> dict[str, Any]:
        """
        Выполняет один запрос к конкретному серверу.
        """

        async with session.post(
            base_url,
            data={"data": query},
            headers={
                "Accept": "application/json",
                "User-Agent": self._user_agent,
            },
        ) as response:
            if response.status != 200:
                response_text = await response.text(
                    errors="replace"
                )
                short_text = self._short_error_text(
                    response_text
                )

                error = OverpassResponseError(
                    f"HTTP {response.status} от {base_url}"
                    + (
                        f": {short_text}"
                        if short_text
                        else ""
                    )
                )

                # Сохраняем статус в объекте ошибки, чтобы
                # execute_query мог решить, нужен ли резервный узел.
                error.status = response.status  # type: ignore[attr-defined]
                raise error

            try:
                payload: Any = await response.json(
                    content_type=None
                )
            except (
                aiohttp.ContentTypeError,
                ValueError,
            ) as error:
                raise OverpassResponseError(
                    f"Некорректный JSON от {base_url}."
                ) from error

        if not isinstance(payload, dict):
            raise OverpassResponseError(
                f"Неожиданный формат ответа от {base_url}."
            )

        elements = payload.get("elements")

        if not isinstance(elements, list):
            raise OverpassResponseError(
                f"В ответе {base_url} отсутствует "
                "список elements."
            )

        return payload

    async def execute_query(
        self,
        query: str,
    ) -> dict[str, Any]:
        """
        Выполняет Overpass QL-запрос.

        Для каждого сервера выполняет до двух попыток.
        При временной ошибке ждёт перед повтором, а затем
        автоматически переходит к следующему серверу.
        """

        normalized_query = query.strip()

        if not normalized_query:
            raise ValueError(
                "Overpass-запрос не может быть пустым."
            )

        attempts: list[str] = []
        attempts_per_server = 2

        for server_number, base_url in enumerate(
            self._base_urls,
            start=1,
        ):
            for attempt_number in range(1, attempts_per_server + 1):
                connector = self._create_connector()

                try:
                    logger.info(
                        "Overpass: сервер %s, попытка %s/%s",
                        base_url,
                        attempt_number,
                        attempts_per_server,
                    )

                    async with aiohttp.ClientSession(
                        connector=connector,
                        timeout=self._timeout,
                    ) as session:
                        payload = await self._request_server(
                            session=session,
                            base_url=base_url,
                            query=normalized_query,
                        )

                    if server_number > 1 or attempt_number > 1:
                        logger.info(
                            "Overpass: запрос успешно выполнен через %s",
                            base_url,
                        )

                    return payload

                except OverpassResponseError as error:
                    status = getattr(error, "status", None)
                    attempts.append(str(error))

                    # Постоянные HTTP-ошибки не следует
                    # маскировать повторными запросами.
                    if (
                        status is not None
                        and status not in self._RETRYABLE_HTTP_STATUSES
                    ):
                        raise

                    logger.warning(
                        "Overpass: временная ошибка ответа: %s",
                        error,
                    )

                except (
                    aiohttp.ClientError,
                    TimeoutError,
                    OSError,
                ) as error:
                    attempts.append(
                        f"{base_url}: {type(error).__name__}: {error}"
                    )

                    logger.warning(
                        "Overpass: ошибка соединения с %s: %s",
                        base_url,
                        type(error).__name__,
                    )

                # Перед второй попыткой на том же сервере
                # даём публичному узлу немного разгрузиться.
                if attempt_number < attempts_per_server:
                    delay_seconds = 1.5 * attempt_number
                    logger.info(
                        "Overpass: повтор через %.1f сек.",
                        delay_seconds,
                    )
                    await asyncio.sleep(delay_seconds)

            logger.warning(
                "Overpass: переключение на следующий сервер после %s",
                base_url,
            )

        details = "; ".join(attempts[-4:])

        raise OverpassNetworkError(
            "Все серверы Overpass временно недоступны."
            + (
                f" Последние ошибки: {details}"
                if details
                else ""
            )
        )

    async def find_food_places(
        self,
        latitude: float,
        longitude: float,
        radius_meters: int = 3000,
        limit: int = 100,
    ) -> dict[str, Any]:
        """
        Ищет рестораны, кафе и точки быстрого питания.
        """

        query = f"""
        [out:json][timeout:40];
        (
          node["amenity"~"^(restaurant|cafe|fast_food)$"]
            (around:{radius_meters},{latitude},{longitude});
          way["amenity"~"^(restaurant|cafe|fast_food)$"]
            (around:{radius_meters},{latitude},{longitude});
          relation["amenity"~"^(restaurant|cafe|fast_food)$"]
            (around:{radius_meters},{latitude},{longitude});
        );
        out center {limit};
        """

        return await self.execute_query(query)

    @staticmethod
    def _merge_elements(
        payloads: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Объединяет ответы Overpass и удаляет дубли OSM."""

        unique_elements: list[dict[str, Any]] = []
        seen_keys: set[tuple[str, int]] = set()

        for payload in payloads:
            elements = payload.get("elements", [])

            if not isinstance(elements, list):
                continue

            for element in elements:
                if not isinstance(element, dict):
                    continue

                osm_type = str(element.get("type") or "")
                osm_id = element.get("id")

                if not isinstance(osm_id, int):
                    continue

                key = (osm_type, osm_id)

                if key in seen_keys:
                    continue

                seen_keys.add(key)
                unique_elements.append(element)

        return unique_elements

    async def _execute_culture_filter_groups(
        self,
        filter_groups: list[list[str]],
        latitude: float,
        longitude: float,
        radius_meters: int,
        limit: int,
    ) -> dict[str, Any]:
        """Выполняет несколько облегчённых культурных запросов."""

        payloads: list[dict[str, Any]] = []
        last_error: OverpassClientError | None = None
        per_group_limit = max(60, min(limit, 120))

        for filter_group in filter_groups:
            query_parts: list[str] = []

            for tag_filter in filter_group:
                for osm_type in ("node", "way", "relation"):
                    query_parts.append(
                        f"{osm_type}{tag_filter}"
                        f"(around:{radius_meters},"
                        f"{latitude},{longitude});"
                    )

            query = (
                "[out:json][timeout:45];\n(\n"
                + "\n".join(query_parts)
                + f"\n);\nout center {per_group_limit};"
            )

            try:
                payloads.append(await self.execute_query(query))
            except OverpassClientError as error:
                # Частичный результат лучше полного отказа: сохраняем
                # успешные группы и продолжаем обработку остальных.
                last_error = error
                logger.warning(
                    "Overpass: не выполнена одна группа культурного запроса: %s",
                    error,
                )

        if not payloads:
            if last_error is not None:
                raise last_error

            raise OverpassResponseError(
                "Overpass не вернул данные по выбранной категории."
            )

        return {
            "version": 0.6,
            "generator": "Business Trip Guide",
            "elements": self._merge_elements(payloads),
        }

    async def find_culture_places(
        self,
        category_key: str,
        latitude: float,
        longitude: float,
        radius_meters: int,
        limit: int = 250,
    ) -> dict[str, Any]:
        """
        Ищет культурные объекты заданной категории.
        """

        # Фильтры категорий намеренно не пересекаются там, где
        # пользователь ожидает строгую выдачу. Например, кнопка
        # «Театры» возвращает только amenity=theatre, без домов
        # культуры и центров искусств.
        filters: dict[str, list[str]] = {
            "sightseeing": [
                '["tourism"~"^(attraction|museum|gallery|viewpoint)$"]',
                '["historic"~"^(castle|fort|ruins|archaeological_site|manor|monument|memorial|building)$"]',
                '["amenity"="theatre"]',
            ],
            "museum": [
                '["tourism"="museum"]',
            ],
            "theatre": [
                '["amenity"="theatre"]',
            ],
            "cinema": [
                '["amenity"="cinema"]',
            ],
            "historic": [
                '["historic"~"^(castle|fort|ruins|archaeological_site|manor|monument|memorial|building)$"]',
            ],
            "park": [
                '["leisure"~"^(park|nature_reserve|garden)$"]',
                '["tourism"="viewpoint"]',
            ],
            "arts": [
                '["amenity"~"^(arts_centre|library|community_centre)$"]',
                '["tourism"="gallery"]',
            ],
            "day_trip": [
                '["historic"="monastery"]["name"]',
                '["amenity"="place_of_worship"]["historic"]["name"]',
                '["amenity"="place_of_worship"]["heritage"]["name"]',
                '["tourism"="museum"]["name"]',
                '["tourism"="attraction"]["name"]',
                '["historic"~"^(castle|fort|ruins|archaeological_site|manor|memorial)$"]["name"]',
                '["craft"]["name"]',
                '["name"~"монастыр|пустын|скит|свят|промыс|хохлом|городецк|ремес|роспис",i]',
                '["place"="town"]["name"]',
                '["leisure"="nature_reserve"]["name"]',
                '["tourism"="viewpoint"]["name"]',
            ],
        }

        selected_filters = filters.get(category_key)

        if not selected_filters:
            raise ValueError(
                f"Неизвестная категория Overpass: {category_key}"
            )

        # Категории с широкими фильтрами разбиваем на несколько
        # небольших запросов. Это заметно снижает риск HTTP 504
        # в крупных городах и на загруженных публичных серверах.
        split_categories = {"arts", "historic", "sightseeing"}

        if category_key in split_categories:
            return await self._execute_culture_filter_groups(
                filter_groups=[[item] for item in selected_filters],
                latitude=latitude,
                longitude=longitude,
                radius_meters=radius_meters,
                limit=limit,
            )

        # Большой запрос day_trip с радиусом до 150 км
        # часто приводит к HTTP 504. Поэтому разбиваем его
        # на несколько небольших последовательных запросов.
        if category_key == "day_trip":
            filter_groups: list[list[str]] = [
                [
                    '["historic"="monastery"]["name"]',
                    '["amenity"="monastery"]["name"]',
                    '["amenity"="place_of_worship"]["name"~"монастыр|пустын|скит|лавр|обитель|свят",i]',
                    '["name"~"монастыр|пустын|скит|лавр|свят|обитель",i]',
                ],
                [
                    '["tourism"="museum"]["name"]',
                    '["craft"]["name"]',
                    '["name"~"промыс|хохлом|городецк|ремес|роспис",i]',
                    '["place"="town"]["name"]',
                ],
                [
                    '["tourism"="attraction"]["name"]',
                    '["historic"~"^(castle|fort|ruins|archaeological_site|manor|memorial)$"]["name"]',
                    '["leisure"="nature_reserve"]["name"]',
                    '["tourism"="viewpoint"]["name"]',
                ],
            ]

            merged_elements: list[dict[str, Any]] = []
            successful_requests = 0
            last_error: OverpassClientError | None = None

            minimum_radius_meters = 10000

            for filter_group in filter_groups:
                outer_query_parts: list[str] = []
                inner_query_parts: list[str] = []

                for tag_filter in filter_group:
                    for osm_type in (
                        "node",
                        "way",
                        "relation",
                    ):
                        outer_query_parts.append(
                            f"{osm_type}{tag_filter}"
                            f"(around:{radius_meters},"
                            f"{latitude},{longitude});"
                        )
                        inner_query_parts.append(
                            f"{osm_type}{tag_filter}"
                            f"(around:{minimum_radius_meters},"
                            f"{latitude},{longitude});"
                        )

                # Разность двух множеств формирует кольцо:
                # объекты не ближе 10 км и не дальше 150 км.
                query = (
                    "[out:json][timeout:50];\n"
                    "(\n"
                    "  (\n"
                    + "\n".join(
                        f"    {part}"
                        for part in outer_query_parts
                    )
                    + "\n  );\n"
                    "  -\n"
                    "  (\n"
                    + "\n".join(
                        f"    {part}"
                        for part in inner_query_parts
                    )
                    + "\n  );\n"
                    ");\n"
                    f"out center {max(limit, 250)};"
                )

                try:
                    payload = await self.execute_query(query)
                except OverpassClientError as error:
                    # Один сбой не должен отменять результаты
                    # уже выполненных групп.
                    last_error = error
                    continue

                successful_requests += 1
                elements = payload.get("elements", [])

                if isinstance(elements, list):
                    merged_elements.extend(
                        element
                        for element in elements
                        if isinstance(element, dict)
                    )

            if successful_requests == 0:
                if last_error is not None:
                    raise last_error

                raise OverpassResponseError(
                    "Overpass не вернул данные "
                    "для поездки за город."
                )

            # Удаляем дубли, появившиеся между группами.
            unique_elements: list[dict[str, Any]] = []
            seen_keys: set[tuple[str, int]] = set()

            for element in merged_elements:
                osm_type = str(element.get("type") or "")
                osm_id = element.get("id")

                if not isinstance(osm_id, int):
                    continue

                key = (osm_type, osm_id)

                if key in seen_keys:
                    continue

                seen_keys.add(key)
                unique_elements.append(element)

            return {
                "version": 0.6,
                "generator": "Business Trip Guide",
                "elements": unique_elements,
            }

        query_parts: list[str] = []

        for tag_filter in selected_filters:
            for osm_type in ("node", "way", "relation"):
                query_parts.append(
                    f"{osm_type}{tag_filter}"
                    f"(around:{radius_meters},"
                    f"{latitude},{longitude});"
                )

        query = (
            "[out:json][timeout:60];\n(\n"
            + "\n".join(query_parts)
            + f"\n);\nout center {limit};"
        )

        return await self.execute_query(query)


    async def find_sightseeing_places(
        self,
        latitude: float,
        longitude: float,
        radius_meters: int = 5000,
        limit: int = 150,
    ) -> dict[str, Any]:
        """
        Ищет достопримечательности и культурные объекты.

        В выборку входят:
        • туристические достопримечательности;
        • музеи и галереи;
        • памятники и мемориалы;
        • исторические объекты;
        • театры;
        • обзорные площадки.
        """

        query = f"""
        [out:json][timeout:50];
        (
          node["tourism"~"^(attraction|museum|gallery|viewpoint)$"]
            (around:{radius_meters},{latitude},{longitude});
          way["tourism"~"^(attraction|museum|gallery|viewpoint)$"]
            (around:{radius_meters},{latitude},{longitude});
          relation["tourism"~"^(attraction|museum|gallery|viewpoint)$"]
            (around:{radius_meters},{latitude},{longitude});

          node["historic"]
            (around:{radius_meters},{latitude},{longitude});
          way["historic"]
            (around:{radius_meters},{latitude},{longitude});
          relation["historic"]
            (around:{radius_meters},{latitude},{longitude});

          node["amenity"="theatre"]
            (around:{radius_meters},{latitude},{longitude});
          way["amenity"="theatre"]
            (around:{radius_meters},{latitude},{longitude});
          relation["amenity"="theatre"]
            (around:{radius_meters},{latitude},{longitude});
        );
        out center {limit};
        """

        return await self.execute_query(query)
