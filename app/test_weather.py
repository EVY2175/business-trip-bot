"""
=========================================================
Ручная проверка погодного сервиса

Назначение:
Получение прогноза Open-Meteo по координатам
Нижнего Новгорода без запуска Telegram-бота.

Проект:
Business Trip Guide
=========================================================
"""

import asyncio
import os
from datetime import date

from dotenv import load_dotenv


from app.services.weather import (
    OpenMeteoWeatherService,
    WeatherServiceError,
)
from app.clients.open_meteo_client import OpenMeteoClient

# Загружаем локальные настройки проекта из файла .env.
load_dotenv()

async def main() -> None:
    """
    Выполняет тестовый запрос к Open-Meteo
    и выводит прогноз по дням.
    """

    # Создаём HTTP-клиент Open-Meteo.
    open_meteo_client = OpenMeteoClient(
        base_url=os.getenv(
            "OPEN_METEO_BASE_URL",
            "https://api.open-meteo.com/v1",
        ),
        proxy_url=os.getenv("PROXY_URL"),
    )

    # Создаём погодный сервис.
    weather_service = OpenMeteoWeatherService(
        client=open_meteo_client,
    )

    try:
        # Координаты Нижнего Новгорода.
        forecasts = await weather_service.get_daily_forecast(
            latitude=56.3269,
            longitude=44.0065,
            start_date=date(2026, 7, 17),
            end_date=date(2026, 7, 19),
        )

    except WeatherServiceError as error:
        print(f"Ошибка погодного сервиса: {error}")
        return
    # Выводим прогноз отдельно для каждого дня.
    for forecast in forecasts:
        print()
        print(
            forecast.forecast_date.strftime("%d.%m.%Y")
        )
        print(f"Условия: {forecast.condition}")
        print(
            "Температура: "
            f"{forecast.temperature_max:+.1f} °C днём, "
            f"{forecast.temperature_min:+.1f} °C ночью"
        )
        print(
            "Вероятность осадков: "
            f"{forecast.precipitation_probability}%"
        )
        print(
            "Количество осадков: "
            f"{forecast.precipitation_sum:.1f} мм"
        )
        print(
            "Максимальный ветер: "
            f"{forecast.wind_speed_max:.1f} км/ч"
        )


if __name__ == "__main__":
    # Запускаем асинхронную тестовую функцию.
    asyncio.run(main())
    