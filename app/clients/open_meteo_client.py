"""
=========================================================
HTTP-клиент Open-Meteo

Назначение:
Модуль отвечает только за сетевое взаимодействие
с Forecast API Open-Meteo.

Клиент:
• формирует HTTP-запрос;
• поддерживает SOCKS5-прокси;
• проверяет HTTP-статус;
• возвращает необработанный JSON.

Клиент не преобразует ответ в модели приложения
и не формирует сообщения для Telegram.

Проект:
Business Trip Guide
=========================================================
"""

from datetime import date
from typing import Any

import aiohttp
from aiohttp_socks import ProxyConnector


class OpenMeteoClientError(Exception):
    """
    Базовая ошибка HTTP-клиента Open-Meteo.
    """


class OpenMeteoNetworkError(OpenMeteoClientError):
    """
    Ошибка подключения к Open-Meteo.
    """


class OpenMeteoResponseError(OpenMeteoClientError):
    """
    Ошибка HTTP-ответа или формата данных Open-Meteo.
    """


class OpenMeteoClient:
    """
    Асинхронный HTTP-клиент Forecast API Open-Meteo.

    Отвечает только за сетевое взаимодействие.

    Не отвечает за:
        • создание моделей DailyWeather;
        • проверку бизнес-правил;
        • формирование рекомендаций;
        • создание Telegram-сообщений.
    """

    def __init__(
        self,
        base_url: str,
        proxy_url: str | None = None,
        timeout_seconds: int = 30,
    ) -> None:
        """
        Создаёт HTTP-клиент Open-Meteo.

        Аргументы:
            base_url:
                Базовый адрес Forecast API.

            proxy_url:
                Необязательный адрес SOCKS5-прокси.

            timeout_seconds:
                Максимальное время ожидания ответа.
        """

        # Удаляем завершающий слеш,
        # чтобы URL всегда формировался одинаково.
        self._base_url = base_url.rstrip("/")

        # Сохраняем адрес локального прокси.
        self._proxy_url = proxy_url

        # Ограничиваем максимальное время запроса.
        self._timeout = aiohttp.ClientTimeout(
            total=timeout_seconds,
        )

    def _create_connector(self) -> aiohttp.BaseConnector:
        """
        Создаёт сетевой коннектор.

        Возвращает:
            SOCKS5-коннектор при наличии прокси
            или обычный TCP-коннектор.
        """

        if self._proxy_url:
            # При локальной разработке направляем запрос
            # через SOCKS5-прокси Hiddify.
            return ProxyConnector.from_url(
                self._proxy_url,
            )

        # На сервере запросы смогут выполняться напрямую.
        return aiohttp.TCPConnector()

    async def get_daily_forecast(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
    ) -> dict[str, Any]:
        """
        Получает необработанный суточный прогноз.

        Аргументы:
            latitude:
                Географическая широта.

            longitude:
                Географическая долгота.

            start_date:
                Дата начала периода.

            end_date:
                Дата окончания периода.

        Возвращает:
            JSON-ответ Open-Meteo в виде словаря.

        Исключения:
            ValueError:
                Если дата окончания раньше даты начала.

            OpenMeteoNetworkError:
                При ошибке подключения или тайм-ауте.

            OpenMeteoResponseError:
                При ошибочном HTTP-ответе или неверном JSON.
        """

        # Проверяем период до обращения к API.
        if end_date < start_date:
            raise ValueError(
                "Дата окончания прогноза не может "
                "быть раньше даты начала."
            )

        # Запрашиваем только необходимые
        # для командировки суточные показатели.
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "daily": ",".join(
                [
                    "weather_code",
                    "temperature_2m_max",
                    "temperature_2m_min",
                    "precipitation_probability_max",
                    "precipitation_sum",
                    "wind_speed_10m_max",
                ]
            ),
            # Часовой пояс определяется по координатам.
            "timezone": "auto",
            "wind_speed_unit": "kmh",
        }

        connector = self._create_connector()

        try:
            # HTTP-сессия существует только
            # на протяжении одного запроса.
            async with aiohttp.ClientSession(
                connector=connector,
                timeout=self._timeout,
                headers={
                    "Accept": "application/json",
                },
            ) as session:
                async with session.get(
                    f"{self._base_url}/forecast",
                    params=params,
                ) as response:
                    if response.status != 200:
                        response_text = await response.text()

                        raise OpenMeteoResponseError(
                            "Open-Meteo вернул HTTP-ошибку "
                            f"{response.status}: "
                            f"{response_text[:500]}"
                        )

                    try:
                        payload: Any = await response.json()

                    except (
                        aiohttp.ContentTypeError,
                        ValueError,
                    ) as error:
                        raise OpenMeteoResponseError(
                            "Open-Meteo вернул некорректный JSON."
                        ) from error

        except OpenMeteoResponseError:
            # Собственные исключения передаём выше без изменения.
            raise

        except (
            aiohttp.ClientError,
            TimeoutError,
            OSError,
        ) as error:
            raise OpenMeteoNetworkError(
                "Не удалось подключиться к Open-Meteo: "
                f"{error}"
            ) from error

        # Forecast API должен возвращать JSON-объект.
        if not isinstance(payload, dict):
            raise OpenMeteoResponseError(
                "Open-Meteo вернул данные "
                "в неожиданном формате."
            )

        return payload
    