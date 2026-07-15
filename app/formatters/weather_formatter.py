"""
=========================================================
Форматирование прогноза погоды

Назначение:
Преобразование моделей DailyWeather в готовый текст
для отправки пользователю в Telegram.

Форматтер не выполняет HTTP-запросы, не обращается
к Open-Meteo и не зависит от aiogram.

Проект:
Business Trip Guide
=========================================================
"""

from collections.abc import Sequence

from app.services.weather import DailyWeather


# Русские названия месяцев в родительном падеже.
_MONTH_NAMES = {
    1: "января",
    2: "февраля",
    3: "марта",
    4: "апреля",
    5: "мая",
    6: "июня",
    7: "июля",
    8: "августа",
    9: "сентября",
    10: "октября",
    11: "ноября",
    12: "декабря",
}


# Русские названия дней недели.
_WEEKDAY_NAMES = {
    0: "понедельник",
    1: "вторник",
    2: "среда",
    3: "четверг",
    4: "пятница",
    5: "суббота",
    6: "воскресенье",
}


def _weather_icon(weather_code: int) -> str:
    """
    Возвращает подходящий значок по коду погоды WMO.
    """

    if weather_code == 0:
        return "☀️"

    if weather_code in {1, 2}:
        return "🌤"

    if weather_code == 3:
        return "☁️"

    if weather_code in {45, 48}:
        return "🌫"

    if weather_code in {
        51,
        53,
        55,
        56,
        57,
        61,
        63,
        65,
        66,
        67,
        80,
        81,
        82,
    }:
        return "🌧"

    if weather_code in {
        71,
        73,
        75,
        77,
        85,
        86,
    }:
        return "🌨"

    if weather_code in {95, 96, 99}:
        return "⛈"

    return "🌤"


def _format_temperature(value: float) -> str:
    """
    Форматирует температуру с явным знаком.
    """

    return f"{value:+.0f}"


def _format_date(forecast: DailyWeather) -> str:
    """
    Формирует дату вида:
    17 июля, пятница
    """

    forecast_date = forecast.forecast_date

    month_name = _MONTH_NAMES[forecast_date.month]
    weekday_name = _WEEKDAY_NAMES[
        forecast_date.weekday()
    ]

    return (
        f"{forecast_date.day} "
        f"{month_name}, "
        f"{weekday_name}"
    )


def _format_daily_forecast(
    forecast: DailyWeather,
) -> str:
    """
    Формирует блок прогноза на один день.
    """

    icon = _weather_icon(
        forecast.weather_code
    )

    return (
        f"{_format_date(forecast)}\n"
        f"{icon} {forecast.condition.capitalize()}\n"
        f"🌡 Днём: "
        f"{_format_temperature(forecast.temperature_max)} °C\n"
        f"🌙 Ночью: "
        f"{_format_temperature(forecast.temperature_min)} °C\n"
        f"☔ Осадки: "
        f"{forecast.precipitation_probability} %"
        f", {forecast.precipitation_sum:.1f} мм\n"
        f"💨 Ветер: до "
        f"{forecast.wind_speed_max:.1f} км/ч"
    )


def build_weather_recommendations(
    forecasts: Sequence[DailyWeather],
) -> list[str]:
    """
    Формирует практические рекомендации по прогнозу.

    Возвращает список строк без заголовка.
    """

    recommendations: list[str] = []

    if not forecasts:
        return recommendations

    max_precipitation_probability = max(
        forecast.precipitation_probability
        for forecast in forecasts
    )

    max_precipitation_sum = max(
        forecast.precipitation_sum
        for forecast in forecasts
    )

    max_wind_speed = max(
        forecast.wind_speed_max
        for forecast in forecasts
    )

    min_temperature = min(
        forecast.temperature_min
        for forecast in forecasts
    )

    max_temperature = max(
        forecast.temperature_max
        for forecast in forecasts
    )

    thunderstorm_expected = any(
        forecast.weather_code in {95, 96, 99}
        for forecast in forecasts
    )

    snow_expected = any(
        forecast.weather_code
        in {
            71,
            73,
            75,
            77,
            85,
            86,
        }
        for forecast in forecasts
    )

    if (
        max_precipitation_probability >= 50
        or max_precipitation_sum >= 1.0
    ):
        recommendations.append(
            "Возьмите зонт или непромокаемую одежду."
        )

    if thunderstorm_expected:
        recommendations.append(
            "Возможна гроза — учитывайте это "
            "при планировании поездок и прогулок."
        )

    if snow_expected:
        recommendations.append(
            "Ожидается снег — подготовьте тёплую "
            "одежду и нескользящую обувь."
        )

    if min_temperature <= 10:
        recommendations.append(
            "Вечером и ночью будет прохладно — "
            "пригодится куртка."
        )

    if max_temperature >= 30:
        recommendations.append(
            "Ожидается жара — возьмите воду "
            "и избегайте длительного пребывания на солнце."
        )

    if max_wind_speed >= 40:
        recommendations.append(
            "Ожидается сильный ветер — соблюдайте "
            "осторожность на улице."
        )
    elif max_wind_speed >= 25:
        recommendations.append(
            "Возможны заметные порывы ветра."
        )

    if not recommendations:
        recommendations.append(
            "Существенных погодных ограничений "
            "для поездки не ожидается."
        )

    return recommendations


def format_weather_forecast(
    city_name: str,
    forecasts: Sequence[DailyWeather],
) -> str:
    """
    Формирует полный прогноз погоды для Telegram.

    Аргументы:
        city_name:
            Название города или полное отображаемое имя.

        forecasts:
            Последовательность прогнозов по дням.

    Возвращает:
        Готовый текст сообщения.
    """

    if not forecasts:
        return (
            "🌤 Прогноз погоды\n\n"
            f"📍 {city_name}\n\n"
            "Прогноз на выбранные даты недоступен."
        )

    daily_blocks = [
        _format_daily_forecast(forecast)
        for forecast in forecasts
    ]

    recommendations = build_weather_recommendations(
        forecasts
    )

    recommendations_text = "\n".join(
        f"• {recommendation}"
        for recommendation in recommendations
    )

    return (
        "🌤 Прогноз погоды\n\n"
        f"📍 {city_name}\n\n"
        f"{'\n\n'.join(daily_blocks)}\n\n"
        "🎒 Рекомендации\n"
        f"{recommendations_text}"
    )