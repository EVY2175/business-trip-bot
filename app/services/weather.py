"""
=========================================================
Сервис прогноза погоды

Назначение:
Получение прогноза погоды через Open-Meteo,
проверка ответа API и преобразование данных
в удобные внутренние модели приложения.

Проект:
Business Trip Guide
=========================================================
"""

from dataclasses import dataclass
from datetime import date
from typing import Any

import aiohttp
from aiohttp_socks import ProxyConnector


@dataclass(slots=True, frozen=True)
class DailyWeather:
    """
    Прогноз погоды на один календарный день.

    Атрибуты:
        forecast_date:
            Дата прогноза.

        weather_code:
            Числовой код погодных условий WMO.

        condition:
            Понятное человеку описание погоды.

        temperature_max:
            Максимальная температура воздуха за день.

        temperature_min:
            Минимальная температура воздуха за день.

        precipitation_probability:
            Максимальная вероятность осадков в процентах.

        precipitation_sum:
            Суммарное количество осадков в миллиметрах.

        wind_speed_max:
            Максимальная скорость ветра в километрах в час.
    """

    forecast_date: date
    weather_code: int
    condition: str
    temperature_max: float
    temperature_min: float
    precipitation_probability: int
    precipitation_sum: float
    wind_speed_max: float


class WeatherServiceError(Exception):
    """
    Базовая ошибка погодного сервиса.
    """


class WeatherNetworkError(WeatherServiceError):
    """
    Ошибка подключения к Open-Meteo.
    """


class WeatherResponseError(WeatherServiceError):
    """
    Ошибка или неожиданный ответ Open-Meteo.
    """


class ForecastUnavailableError(WeatherServiceError):
    """
    Прогноз на запрошенный период недоступен.
    """


def describe_weather_code(weather_code: int) -> str:
    """
    Преобразует погодный код WMO в описание на русском языке.

    Аргументы:
        weather_code:
            Числовой код погодных условий из Open-Meteo.

    Возвращает:
        Текстовое описание погодных условий.
    """

    # Коды соответствуют таблице Weather Interpretation Codes,
    # которую использует Open-Meteo.
    descriptions = {
        0: "ясно",
        1: "преимущественно ясно",
        2: "переменная облачность",
        3: "пасмурно",
        45: "туман",
        48: "изморозевый туман",
        51: "слабая морось",
        53: "умеренная морось",
        55: "сильная морось",
        56: "слабая ледяная морось",
        57: "сильная ледяная морось",
        61: "небольшой дождь",
        63: "умеренный дождь",
        65: "сильный дождь",
        66: "слабый ледяной дождь",
        67: "сильный ледяной дождь",
        71: "небольшой снег",
        73: "умеренный снег",
        75: "сильный снег",
        77: "снежные зёрна",
        80: "небольшие ливни",
        81: "умеренные ливни",
        82: "сильные ливни",
        85: "небольшие снежные ливни",
        86: "сильные снежные ливни",
        95: "гроза",
        96: "гроза с небольшим градом",
        99: "гроза с сильным градом",
    }

    # Для неизвестного кода возвращаем нейтральное описание,
    # чтобы приложение не завершилось с ошибкой.
    return descriptions.get(
        weather_code,
        "погодные условия не определены",
    )


class OpenMeteoWeatherService:
    """
    Асинхронный клиент прогноза погоды Open-Meteo.

    Отвечает за:
        • формирование параметров запроса;
        • подключение напрямую или через SOCKS5;
        • проверку HTTP-ответа;
        • преобразование JSON в DailyWeather.
    """

    def __init__(
        self,
        base_url: str,
        proxy_url: str | None = None,
        timeout_seconds: int = 30,
    ) -> None:
        """
        Создаёт экземпляр погодного сервиса.

        Аргументы:
            base_url:
                Базовый адрес Forecast API Open-Meteo.

            proxy_url:
                Необязательный адрес SOCKS5-прокси.

            timeout_seconds:
                Максимальное время ожидания ответа.
        """

        # Удаляем завершающий слеш для корректного URL.
        self._base_url = base_url.rstrip("/")

        # Сохраняем адрес прокси.
        self._proxy_url = proxy_url

        # Ограничиваем продолжительность сетевого запроса.
        self._timeout = aiohttp.ClientTimeout(
            total=timeout_seconds
        )

    def _create_connector(self) -> aiohttp.BaseConnector:
        """
        Создаёт сетевой коннектор для HTTP-сессии.
        """

        if self._proxy_url:
            # При локальной разработке направляем запрос
            # через SOCKS5-прокси Hiddify.
            return ProxyConnector.from_url(
                self._proxy_url
            )

        # На сервере сервис сможет работать напрямую.
        return aiohttp.TCPConnector()

    async def get_daily_forecast(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
    ) -> list[DailyWeather]:
        """
        Получает суточный прогноз на заданный период.

        Аргументы:
            latitude:
                Географическая широта города.

            longitude:
                Географическая долгота города.

            start_date:
                Начало периода прогноза.

            end_date:
                Окончание периода прогноза.

        Возвращает:
            Список объектов DailyWeather.

        Исключения:
            ValueError:
                Если даты переданы в неправильном порядке.

            WeatherNetworkError:
                При ошибке соединения.

            WeatherResponseError:
                При ошибке или повреждённом ответе API.

            ForecastUnavailableError:
                Если API не вернул прогноз на заданные даты.
        """

        # Проверяем правильный порядок дат до обращения к API.
        if end_date < start_date:
            raise ValueError(
                "Дата окончания прогноза не может "
                "быть раньше даты начала."
            )

        # Запрашиваем только необходимые суточные показатели.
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
            # Автоматически выбираем часовой пояс
            # по переданным координатам.
            "timezone": "auto",
            "wind_speed_unit": "kmh",
        }

        connector = self._create_connector()

        try:
            # Создаём HTTP-сессию только на время запроса.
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
                    # Open-Meteo может вернуть JSON с описанием ошибки.
                    if response.status != 200:
                        response_text = await response.text()

                        raise WeatherResponseError(
                            "Open-Meteo вернул ошибку "
                            f"{response.status}: "
                            f"{response_text[:500]}"
                        )

                    payload: Any = await response.json()

        except WeatherResponseError:
            # Наши собственные ошибки передаём выше без изменения.
            raise

        except (
            aiohttp.ClientError,
            TimeoutError,
            OSError,
        ) as error:
            raise WeatherNetworkError(
                "Не удалось подключиться к Open-Meteo: "
                f"{error}"
            ) from error

        # Проверяем верхний уровень ответа.
        if not isinstance(payload, dict):
            raise WeatherResponseError(
                "Open-Meteo вернул данные "
                "в неожиданном формате."
            )

        daily = payload.get("daily")

        if not isinstance(daily, dict):
            raise ForecastUnavailableError(
                "Open-Meteo не вернул суточный прогноз."
            )

        # Получаем массивы показателей из ответа.
        times = daily.get("time")
        weather_codes = daily.get("weather_code")
        temperatures_max = daily.get("temperature_2m_max")
        temperatures_min = daily.get("temperature_2m_min")
        precipitation_probabilities = daily.get(
            "precipitation_probability_max"
        )
        precipitation_sums = daily.get(
            "precipitation_sum"
        )
        wind_speeds_max = daily.get(
            "wind_speed_10m_max"
        )

        arrays = [
            times,
            weather_codes,
            temperatures_max,
            temperatures_min,
            precipitation_probabilities,
            precipitation_sums,
            wind_speeds_max,
        ]

        # Каждый показатель должен быть представлен списком.
        if not all(isinstance(item, list) for item in arrays):
            raise WeatherResponseError(
                "Open-Meteo вернул неполный прогноз."
            )

        # Все массивы должны содержать одинаковое число дней.
        lengths = {len(item) for item in arrays}

        if len(lengths) != 1:
            raise WeatherResponseError(
                "Массивы прогноза имеют разную длину."
            )

        if not times:
            raise ForecastUnavailableError(
                "Прогноз на выбранные даты отсутствует."
            )

        forecasts: list[DailyWeather] = []

        # Объединяем значения одного дня
        # в структурированный объект DailyWeather.
        for index, forecast_date_text in enumerate(times):
            try:
                weather_code = int(
                    weather_codes[index]
                )

                forecast = DailyWeather(
                    forecast_date=date.fromisoformat(
                        str(forecast_date_text)
                    ),
                    weather_code=weather_code,
                    condition=describe_weather_code(
                        weather_code
                    ),
                    temperature_max=float(
                        temperatures_max[index]
                    ),
                    temperature_min=float(
                        temperatures_min[index]
                    ),
                    precipitation_probability=int(
                        precipitation_probabilities[index]
                        or 0
                    ),
                    precipitation_sum=float(
                        precipitation_sums[index]
                        or 0
                    ),
                    wind_speed_max=float(
                        wind_speeds_max[index]
                        or 0
                    ),
                )

            except (
                IndexError,
                TypeError,
                ValueError,
            ) as error:
                raise WeatherResponseError(
                    "Не удалось обработать один "
                    "из дней прогноза."
                ) from error

            forecasts.append(forecast)

        return forecasts
    