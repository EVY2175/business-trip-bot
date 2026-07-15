"""
=========================================================
Обработчики сценария командировки

Назначение:
Модуль содержит весь диалог создания командировки:
ввод и проверку города, выбор населённого пункта,
ввод дат, подтверждение, изменение данных
и отмену сценария.

Проект:
Business Trip Guide
=========================================================
"""

import os
from datetime import datetime

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dotenv import load_dotenv

from app.clients.nominatim_client import NominatimClient
from app.clients.open_meteo_client import OpenMeteoClient
from app.formatters import format_weather_forecast
from app.keyboards.city_selection import (
    build_city_selection_keyboard,
)
from app.keyboards.inline import (
    confirmation_keyboard,
    main_keyboard,
)
from app.models.location import CityLocation
from app.services.city_search_service import (
    CityAmbiguousError,
    CityNotFoundError,
    CitySearchService,
)
from app.services.geocoder import (
    GeocoderError,
    NominatimGeocoder,
)
from app.services.trip_service import TripService
from app.services.weather import (
    OpenMeteoWeatherService,
    WeatherServiceError,
)
from app.states.trip import TripForm
from app.utils.validators import parse_trip_dates


# Загружаем настройки приложения из файла .env.
load_dotenv()


# Создаём HTTP-клиент Nominatim.
nominatim_client = NominatimClient(
    base_url=os.getenv(
        "NOMINATIM_BASE_URL",
        "https://nominatim.openstreetmap.org",
    ),
    user_agent=os.getenv(
        "NOMINATIM_USER_AGENT",
        "BusinessTripGuideBot/0.1",
    ),
    proxy_url=os.getenv("PROXY_URL"),
)


# Создаём сервис геокодирования.
geocoder = NominatimGeocoder(
    client=nominatim_client,
)


# Создаём сервис международного поиска городов.
city_search_service = CitySearchService(
    geocoder=geocoder,
)


# Создаём сервис управления командировками.
trip_service = TripService(
    city_search_service=city_search_service,
)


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


# Создаём отдельный роутер сценария командировки.
router = Router(name="trip")


async def save_selected_city(
    state: FSMContext,
    city: CityLocation,
) -> None:
    """
    Сохраняет выбранный населённый пункт в FSM.

    После сохранения переводит пользователя
    к этапу ввода дат командировки.
    """

    # Получаем уже сохранённые данные сценария.
    data = await state.get_data()

    # Удаляем временный список кандидатов.
    data.pop("city_candidates", None)

    # Сохраняем полные сведения о выбранном городе.
    await state.set_data(
        {
            **data,
            "city": city.name,
            "city_display_name": city.display_name,
            "country": city.country,
            "country_code": city.country_code,
            "region": city.region,
            "latitude": city.latitude,
            "longitude": city.longitude,
            "location_type": city.location_type,
            "osm_id": city.osm_id,
            "osm_type": city.osm_type,
        }
    )

    # Переходим к этапу ввода дат.
    await state.set_state(
        TripForm.waiting_for_dates
    )


@router.callback_query(F.data == "new_trip")
async def new_trip_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Начинает создание новой командировки.
    """

    await callback.answer()
    await state.clear()
    await state.set_state(TripForm.waiting_for_city)

    if callback.message:
        await callback.message.answer(
            "Введите город назначения.\n\n"
            "Можно указать страну, например:\n"
            "• Санкт-Петербург, Россия\n"
            "• Санкт-Петербург, США\n"
            "• Paris France"
        )


@router.message(
    TripForm.waiting_for_city,
    F.text,
)
async def city_handler(
    message: Message,
    state: FSMContext,
) -> None:
    """
    Проверяет введённый населённый пункт.

    При одном результате переходит к вводу дат.
    При нескольких вариантах предлагает выбор.
    """

    city_query = message.text.strip()

    try:
        city = await trip_service.find_city(city_query)

    except ValueError:
        await message.answer(
            "Название города слишком короткое.\n\n"
            "Введите минимум два символа."
        )
        return

    except CityNotFoundError:
        await message.answer(
            "❌ Такой город не найден.\n\n"
            "Проверьте написание и при необходимости "
            "укажите страну.\n\n"
            "Примеры:\n"
            "• Санкт-Петербург, Россия\n"
            "• Санкт-Петербург, США\n"
            "• Paris France"
        )
        return

    except CityAmbiguousError as error:
        await state.update_data(
            city_candidates=[
                candidate.to_dict()
                for candidate in error.candidates
            ]
        )

        await state.set_state(
            TripForm.waiting_for_city_selection
        )

        await message.answer(
            "Найдено несколько подходящих вариантов.\n\n"
            "Выберите нужный населённый пункт:",
            reply_markup=build_city_selection_keyboard(
                error.candidates
            ),
        )
        return

    except GeocoderError:
        await message.answer(
            "⚠️ Сервис поиска городов временно недоступен.\n\n"
            "Попробуйте повторить запрос немного позже."
        )
        return

    await save_selected_city(
        state=state,
        city=city,
    )

    await message.answer(
        "✅ Город найден.\n\n"
        f"📍 {city.display_name}\n"
        f"📌 Координаты: "
        f"{city.latitude:.5f}, {city.longitude:.5f}\n\n"
        "Введите даты командировки в формате:\n"
        "17.07.2026-19.07.2026"
    )


@router.callback_query(
    TripForm.waiting_for_city_selection,
    F.data.startswith("select_city:"),
)
async def select_city_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Обрабатывает выбор населённого пункта
    из списка найденных вариантов.
    """

    await callback.answer()

    try:
        candidate_index = int(
            callback.data.split(":", maxsplit=1)[1]
        )
    except (
        AttributeError,
        IndexError,
        ValueError,
    ):
        if callback.message:
            await callback.message.answer(
                "Не удалось определить выбранный город.\n\n"
                "Начните создание командировки заново."
            )
        await state.clear()
        return

    data = await state.get_data()
    candidates_data = data.get("city_candidates", [])

    if not isinstance(candidates_data, list):
        candidates_data = []

    if not 0 <= candidate_index < len(candidates_data):
        if callback.message:
            await callback.message.answer(
                "Список найденных городов устарел.\n\n"
                "Начните создание командировки заново."
            )
        await state.clear()
        return

    try:
        selected_city = CityLocation.from_dict(
            candidates_data[candidate_index]
        )
    except (
        KeyError,
        TypeError,
        ValueError,
    ):
        if callback.message:
            await callback.message.answer(
                "Не удалось обработать выбранный город.\n\n"
                "Начните создание командировки заново."
            )
        await state.clear()
        return

    await save_selected_city(
        state=state,
        city=selected_city,
    )

    if callback.message:
        await callback.message.answer(
            "✅ Город выбран.\n\n"
            f"📍 {selected_city.display_name}\n"
            f"📌 Координаты: "
            f"{selected_city.latitude:.5f}, "
            f"{selected_city.longitude:.5f}\n\n"
            "Введите даты командировки в формате:\n"
            "17.07.2026-19.07.2026"
        )


@router.message(
    TripForm.waiting_for_dates,
    F.text,
)
async def dates_handler(
    message: Message,
    state: FSMContext,
) -> None:
    """
    Проверяет и сохраняет даты командировки.
    """

    parsed_dates = parse_trip_dates(message.text)

    if not parsed_dates:
        await message.answer(
            "Не удалось распознать даты.\n\n"
            "Используйте формат:\n"
            "17.07.2026-19.07.2026\n\n"
            "Дата окончания не должна быть раньше даты начала."
        )
        return

    start_date, end_date = parsed_dates

    await state.update_data(
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
    )

    data = await state.get_data()

    city = data["city"]
    city_display_name = data["city_display_name"]
    country = data.get("country", "")
    region = data.get("region", "")
    latitude = data["latitude"]
    longitude = data["longitude"]

    await state.set_state(
        TripForm.waiting_for_confirmation
    )

    region_line = (
        f"🗺 Регион: {region}\n"
        if region
        else ""
    )
    country_line = (
        f"🌍 Страна: {country}\n"
        if country
        else ""
    )

    await message.answer(
        "Проверьте данные командировки:\n\n"
        f"📍 Город: {city}\n"
        f"{region_line}"
        f"{country_line}"
        f"🗺 Полное название: {city_display_name}\n"
        f"📌 Координаты: {latitude:.5f}, {longitude:.5f}\n"
        f"📅 Начало: {start_date.strftime('%d.%m.%Y')}\n"
        f"📅 Окончание: {end_date.strftime('%d.%m.%Y')}\n\n"
        "Всё верно?",
        reply_markup=confirmation_keyboard,
    )


@router.callback_query(
    TripForm.waiting_for_confirmation,
    F.data == "confirm_trip",
)
async def confirm_trip_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Подтверждает командировку и отправляет прогноз погоды.
    """

    await callback.answer()

    data = await state.get_data()

    city = data["city"]
    city_display_name = data["city_display_name"]
    country = data.get("country", "")
    region = data.get("region", "")
    latitude = float(data["latitude"])
    longitude = float(data["longitude"])

    start_date = datetime.strptime(
        data["start_date"],
        "%Y-%m-%d",
    )
    end_date = datetime.strptime(
        data["end_date"],
        "%Y-%m-%d",
    )

    region_line = (
        f"🗺 {region}\n"
        if region
        else ""
    )
    country_line = (
        f"🌍 {country}\n"
        if country
        else ""
    )

    if callback.message:
        await callback.message.answer(
            "✅ Командировка сохранена.\n\n"
            f"📍 {city}\n"
            f"{region_line}"
            f"{country_line}"
            f"📌 {latitude:.5f}, {longitude:.5f}\n"
            f"📅 {start_date.strftime('%d.%m.%Y')} — "
            f"{end_date.strftime('%d.%m.%Y')}"
        )

        await callback.message.answer(
            "🌤 Получаю прогноз погоды..."
        )

    try:
        forecasts = await weather_service.get_daily_forecast(
            latitude=latitude,
            longitude=longitude,
            start_date=start_date.date(),
            end_date=end_date.date(),
        )

        weather_text = format_weather_forecast(
            city_name=city_display_name,
            forecasts=forecasts,
        )

        if callback.message:
            await callback.message.answer(
                weather_text,
                reply_markup=main_keyboard,
            )

    except WeatherServiceError:
        if callback.message:
            await callback.message.answer(
                "⚠️ Командировка сохранена, но прогноз погоды "
                "на выбранные даты сейчас получить не удалось.",
                reply_markup=main_keyboard,
            )

    finally:
        await state.clear()


@router.callback_query(
    TripForm.waiting_for_confirmation,
    F.data == "change_city",
)
async def change_city_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Возвращает пользователя к изменению города.
    """

    await callback.answer()

    data = await state.get_data()

    city_keys = {
        "city",
        "city_display_name",
        "city_candidates",
        "country",
        "country_code",
        "region",
        "latitude",
        "longitude",
        "location_type",
        "osm_id",
        "osm_type",
    }

    filtered_data = {
        key: value
        for key, value in data.items()
        if key not in city_keys
    }

    await state.set_data(filtered_data)
    await state.set_state(TripForm.waiting_for_city)

    if callback.message:
        await callback.message.answer(
            "Введите новое название города.\n\n"
            "При необходимости укажите страну:"
        )


@router.callback_query(
    TripForm.waiting_for_confirmation,
    F.data == "change_dates",
)
async def change_dates_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Возвращает пользователя к изменению дат.
    """

    await callback.answer()
    await state.set_state(TripForm.waiting_for_dates)

    if callback.message:
        await callback.message.answer(
            "Введите новые даты в формате:\n"
            "17.07.2026-19.07.2026"
        )


@router.callback_query(F.data == "cancel_trip")
async def cancel_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Отменяет создание командировки.
    """

    await callback.answer()
    await state.clear()

    if callback.message:
        await callback.message.answer(
            "Создание командировки отменено.",
            reply_markup=main_keyboard,
        )
