"""
=========================================================
HTTP-клиент Nominatim

Назначение:
Модуль отвечает только за сетевое взаимодействие
с геокодирующим API Nominatim.

Клиент:
• формирует HTTP-запрос;
• поддерживает SOCKS5-прокси;
• проверяет HTTP-ответ;
• возвращает необработанные данные API.

Клиент не содержит бизнес-логику и не создаёт модели
CityLocation. Преобразование данных выполняется
в сервисном слое приложения.

Проект:
Business Trip Guide
=========================================================
"""

from typing import Any

import aiohttp
from aiohttp_socks import ProxyConnector


class NominatimClientError(Exception):
    """
    Базовая ошибка HTTP-клиента Nominatim.
    """


class NominatimNetworkError(NominatimClientError):
    """
    Ошибка подключения к серверу Nominatim.
    """


class NominatimResponseError(NominatimClientError):
    """
    Ошибка HTTP-ответа или неожиданного формата данных.
    """


class NominatimClient:
    """
    Асинхронный HTTP-клиент Nominatim.

    Отвечает исключительно за сетевое взаимодействие
    с внешним API.

    Не отвечает за:
        • выбор подходящего города;
        • преобразование JSON в модели приложения;
        • проверку бизнес-правил;
        • формирование сообщений Telegram.
    """

    def __init__(
        self,
        base_url: str,
        user_agent: str,
        proxy_url: str | None = None,
        timeout_seconds: int = 20,
    ) -> None:
        """
        Создаёт HTTP-клиент Nominatim.

        Аргументы:
            base_url:
                Базовый адрес API Nominatim.

            user_agent:
                Идентификатор нашего приложения,
                передаваемый в HTTP-заголовке User-Agent.

            proxy_url:
                Необязательный адрес SOCKS5-прокси.

            timeout_seconds:
                Максимальное время ожидания ответа API.
        """

        # Удаляем завершающий слеш, чтобы URL формировался
        # одинаково независимо от значения в .env.
        self._base_url = base_url.rstrip("/")

        # User-Agent требуется для идентификации приложения.
        self._user_agent = user_agent

        # Прокси используется при локальной разработке.
        self._proxy_url = proxy_url

        # Тайм-аут защищает приложение от бесконечного ожидания.
        self._timeout = aiohttp.ClientTimeout(
            total=timeout_seconds,
        )

    def _create_connector(self) -> aiohttp.BaseConnector:
        """
        Создаёт сетевой коннектор.

        Возвращает:
            Коннектор с SOCKS5-прокси или обычный
            TCP-коннектор для прямого подключения.
        """

        if self._proxy_url:
            # При наличии прокси направляем сетевой запрос
            # через локальный SOCKS5-сервер Hiddify.
            return ProxyConnector.from_url(
                self._proxy_url,
            )

        # При развертывании на сервере запросы смогут
        # выполняться напрямую, без локального прокси.
        return aiohttp.TCPConnector()

    async def search(
        self,
        query: str,
        country_code: str | None = None,
        limit: int = 5,
        language: str = "ru",
    ) -> list[dict[str, Any]]:
        """
        Выполняет поиск населённых пунктов через Nominatim.

        Аргументы:
            query:
                Название населённого пункта.

            country_code:
                Двухбуквенный код страны.

            limit:
                Максимальное количество результатов.

            language:
                Предпочтительный язык ответа.

        Возвращает:
            Список словарей с необработанными данными API.

        Исключения:
            ValueError:
                Если поисковая строка пустая.

            NominatimNetworkError:
                При ошибке сети или тайм-ауте.

            NominatimResponseError:
                При ошибочном HTTP-ответе или неверном JSON.
        """

        # Нормализуем поисковую строку.
        normalized_query = query.strip()

        if not normalized_query:
            raise ValueError(
                "Поисковый запрос не может быть пустым."
            )

        # Ограничиваем число результатов безопасным диапазоном.
        safe_limit = max(1, min(limit, 10))

        # Формируем параметры официального Search API.
        # Формируем параметры поиска.
        #
        # featureType=settlement ограничивает результаты
        # населёнными пунктами и исключает магазины, салоны,
        # рестораны, гостиницы и другие точки интереса.
        # Формируем параметры официального Search API.
        # Формируем параметры поиска населённых пунктов.
        params = {
            "q": normalized_query,
            "format": "jsonv2",
            "addressdetails": 1,
            "limit": safe_limit,
            "accept-language": language,
            "featureType": "settlement",
        }

        # Ограничение по стране добавляем только тогда,
        # когда пользователь явно указал страну.
        if country_code:
            params["countrycodes"] = country_code.lower()

        # Формируем HTTP-заголовки запроса.
        headers = {
            "User-Agent": self._user_agent,
            "Accept": "application/json",
        }

        # Создаём подходящий сетевой коннектор.
        connector = self._create_connector()

        try:
            # Сессия существует только во время одного запроса.
            async with aiohttp.ClientSession(
                connector=connector,
                timeout=self._timeout,
                headers=headers,
            ) as session:
                async with session.get(
                    f"{self._base_url}/search",
                    params=params,
                ) as response:
                    # Проверяем успешность HTTP-запроса.
                    if response.status != 200:
                        response_text = await response.text()

                        raise NominatimResponseError(
                            "Nominatim вернул HTTP-ошибку "
                            f"{response.status}: "
                            f"{response_text[:300]}"
                        )

                    # Получаем JSON-ответ сервера.
                    payload: Any = await response.json()

        except NominatimResponseError:
            # Наши собственные ошибки передаём выше
            # без дополнительного оборачивания.
            raise

        except (
            aiohttp.ClientError,
            TimeoutError,
            OSError,
        ) as error:
            # Преобразуем техническую ошибку сети
            # в понятное исключение нашего клиента.
            raise NominatimNetworkError(
                "Не удалось подключиться к Nominatim: "
                f"{error}"
            ) from error

        # Search API должен возвращать JSON-массив.
        if not isinstance(payload, list):
            raise NominatimResponseError(
                "Nominatim вернул данные "
                "в неожиданном формате."
            )

        # Проверяем, что каждый элемент массива является словарём.
        results = [
            item
            for item in payload
            if isinstance(item, dict)
        ]

        return results
