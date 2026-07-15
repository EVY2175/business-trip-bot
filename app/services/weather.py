"""
=========================================================
Сервис прогноза погоды

Назначение:
Получение прогноза погоды через OpenMeteoClient,
проверка ответа API и преобразование данных
во внутренние модели приложения.

Проект:
Business Trip Guide
=========================================================
"""

from dataclasses import dataclass
from datetime import date
from typing import Any

from app.clients.open_meteo_client import (
    OpenMeteoClient,
    OpenMeteoNetworkError,
    OpenMeteoResponseError,
)


@dataclass(slots=True, frozen=True)
class DailyWeather:
    """
    Прогноз погоды на один календарный день.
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
    Преобразует погодный код WMO
    в описание на русском языке.
    """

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

    return descriptions.get(
        weather_code,
        "погодные условия не определены",
    )


class OpenMeteoWeatherService:
    """
    Сервис обработки прогноза погоды Open-Meteo.

    HTTP-запрос выполняет OpenMeteoClient.
    Сервис проверяет данные и создаёт DailyWeather.
    """

    def __init__(
        self,
        client: OpenMeteoClient,
    ) -> None:
        """
        Создаёт сервис прогноза погоды.
        """

        self._client = client

    async def get_daily_forecast(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
    ) -> list[DailyWeather]:
        """
        Получает суточный прогноз на заданный период.
        """

        if end_date < start_date:
            raise ValueError(
                "Дата окончания прогноза не может "
                "быть раньше даты начала."
            )

        try:
            payload = await self._client.get_daily_forecast(
                latitude=latitude,
                longitude=longitude,
                start_date=start_date,
                end_date=end_date,
            )

        except OpenMeteoNetworkError as error:
            raise WeatherNetworkError(
                str(error)
            ) from error

        except OpenMeteoResponseError as error:
            raise WeatherResponseError(
                str(error)
            ) from error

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

        arrays: list[Any] = [
            times,
            weather_codes,
            temperatures_max,
            temperatures_min,
            precipitation_probabilities,
            precipitation_sums,
            wind_speeds_max,
        ]

        if not all(isinstance(item, list) for item in arrays):
            raise WeatherResponseError(
                "Open-Meteo вернул неполный прогноз."
            )

        lengths = {
            len(item)
            for item in arrays
            if isinstance(item, list)
        }

        if len(lengths) != 1:
            raise WeatherResponseError(
                "Массивы прогноза имеют разную длину."
            )

        if not times:
            raise ForecastUnavailableError(
                "Прогноз на выбранные даты отсутствует."
            )

        forecasts: list[DailyWeather] = []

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
