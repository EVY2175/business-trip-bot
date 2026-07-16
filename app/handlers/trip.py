"""
=========================================================
Обработчики сценария командировки

Назначение:
Модуль содержит диалог создания командировки, получение
прогноза погоды и поиск заведений питания рядом с городом.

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
from app.clients.overpass_client import OverpassClient
from app.formatters import (
    format_food_places,
    format_weather_forecast,
)
from app.keyboards.city_selection import (
    build_city_selection_keyboard,
)
from app.keyboards.inline import (
    confirmation_keyboard,
    main_keyboard,
    stay_location_actions_keyboard,
    stay_location_input_keyboard,
    trip_actions_keyboard,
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
    PlaceNotFoundError,
)
from app.services.location_context_service import (
    LocationContextError,
    LocationContextService,
)
from app.services.place_search_service import (
    PlaceSearchService,
    PlaceSearchServiceError,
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


# Создаём отдельный роутер сценария командировки.
router = Router(name="trip")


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


# Создаём HTTP-клиент Overpass API.
overpass_client = OverpassClient(
    base_url=os.getenv(
        "OVERPASS_BASE_URL",
        "https://overpass-api.de/api/interpreter",
    ),
    proxy_url=os.getenv("PROXY_URL"),
)


# Создаём универсальный сервис поиска городских объектов.
place_search_service = PlaceSearchService(
    client=overpass_client,
)


# Создаём сервис выбора точки для рекомендаций.
location_context_service = LocationContextService()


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

    region_line = f"🗺 {region}\n" if region else ""
    country_line = f"🌍 {country}\n" if country else ""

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
                reply_markup=trip_actions_keyboard,
            )

    except WeatherServiceError:
        if callback.message:
            await callback.message.answer(
                "⚠️ Командировка сохранена, но прогноз погоды "
                "на выбранные даты сейчас получить не удалось.",
                reply_markup=trip_actions_keyboard,
            )

    finally:
        # Завершаем текущий FSM-сценарий,
        # но сохраняем данные последней командировки.
        await state.set_state(None)


@router.callback_query(F.data == "set_stay_location")
async def set_stay_location_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Запускает ввод гостиницы, офиса или места встречи.
    """

    await callback.answer()
    data = await state.get_data()

    if not data.get("city_display_name"):
        if callback.message:
            await callback.message.answer(
                "Сначала создайте командировку и выберите город.",
                reply_markup=main_keyboard,
            )
        return

    await state.set_state(TripForm.waiting_for_stay_location)

    if callback.message:
        await callback.message.answer(
            "📍 Сейчас поиск рекомендаций выполняется относительно "
            "центра города.\n\n"
            "Чтобы сделать результаты точнее, введите адрес "
            "гостиницы, офиса или места встречи.\n\n"
            "Примеры:\n"
            "• ул. Ленина, 25\n"
            "• Hilton Garden Inn Perm\n"
            "• БЦ Москва-Сити\n\n"
            "Название выбранного города будет автоматически "
            "добавлено к запросу.",
            reply_markup=stay_location_input_keyboard,
        )


@router.message(
    TripForm.waiting_for_stay_location,
    F.text,
)
async def stay_location_handler(
    message: Message,
    state: FSMContext,
) -> None:
    """
    Находит и сохраняет место пребывания пользователя.
    """

    query = message.text.strip()
    data = await state.get_data()
    city_display_name = data.get("city_display_name")
    country_code = data.get("country_code")

    if not city_display_name:
        await state.set_state(None)
        await message.answer(
            "Данные командировки не найдены. "
            "Создайте новую командировку.",
            reply_markup=main_keyboard,
        )
        return

    await message.answer("🔎 Ищу указанное место...")

    try:
        stay_location = await geocoder.search_stay_location(
            query=query,
            city_display_name=str(city_display_name),
            country_code=(str(country_code) if country_code else None),
        )
    except ValueError as error:
        await message.answer(
            f"❌ {error}\n\nПопробуйте ввести адрес точнее.",
            reply_markup=stay_location_input_keyboard,
        )
        return
    except PlaceNotFoundError:
        await message.answer(
            "❌ Место не найдено.\n\n"
            "Уточните запрос: добавьте улицу, номер дома, "
            "название гостиницы или организации.",
            reply_markup=stay_location_input_keyboard,
        )
        return
    except GeocoderError:
        await message.answer(
            "⚠️ Сервис поиска адресов временно недоступен.\n\n"
            "Попробуйте повторить запрос немного позже.",
            reply_markup=stay_location_input_keyboard,
        )
        return

    await state.update_data(
        stay_name=stay_location.name,
        stay_display_name=stay_location.display_name,
        stay_latitude=stay_location.latitude,
        stay_longitude=stay_location.longitude,
        stay_location_type=stay_location.location_type,
        stay_osm_id=stay_location.osm_id,
        stay_osm_type=stay_location.osm_type,
    )
    await state.set_state(None)

    await message.answer(
        "✅ Место поиска сохранено.\n\n"
        f"📍 {stay_location.display_name}\n"
        f"📌 Координаты: {stay_location.latitude:.5f}, "
        f"{stay_location.longitude:.5f}\n\n"
        "Теперь рестораны и другие рекомендации будут "
        "искаться относительно этого места.",
        reply_markup=stay_location_actions_keyboard,
    )


@router.callback_query(F.data == "cancel_stay_location")
async def cancel_stay_location_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Отменяет ввод места пребывания."""

    await callback.answer()
    await state.set_state(None)

    if callback.message:
        await callback.message.answer(
            "Ввод места поиска отменён.",
            reply_markup=trip_actions_keyboard,
        )


@router.callback_query(F.data == "clear_stay_location")
async def clear_stay_location_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Возвращает поиск к центру города."""

    await callback.answer()
    data = await state.get_data()
    stay_keys = {
        "stay_name", "stay_display_name", "stay_latitude",
        "stay_longitude", "stay_location_type", "stay_osm_id",
        "stay_osm_type",
    }
    filtered_data = {
        key: value
        for key, value in data.items()
        if key not in stay_keys
    }
    await state.set_data(filtered_data)
    await state.set_state(None)

    if callback.message:
        await callback.message.answer(
            "✅ Место поиска удалено.\n\n"
            "Рекомендации снова будут строиться "
            "относительно центра города.",
            reply_markup=trip_actions_keyboard,
        )


@router.callback_query(F.data == "show_food_places")
async def show_food_places_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Показывает рестораны и кафе рядом
    с выбранной точкой поиска.
    """

    await callback.answer()

    # Получаем данные последней командировки.
    data = await state.get_data()
    city_display_name = data.get("city_display_name")

    # Без сохранённого города определить точку поиска невозможно.
    if not city_display_name:
        if callback.message:
            await callback.message.answer(
                "Не удалось получить данные последней "
                "командировки.\n\n"
                "Создайте новую командировку.",
                reply_markup=main_keyboard,
            )
        return

    try:
        # Выбираем адрес пребывания, если он указан.
        # В противном случае используем центр города.
        search_point = location_context_service.get_search_point(
            data
        )

    except LocationContextError:
        if callback.message:
            await callback.message.answer(
                "Не удалось определить точку поиска.\n\n"
                "Создайте новую командировку.",
                reply_markup=main_keyboard,
            )
        return

    if callback.message:
        await callback.message.answer(
            "🍽 Ищу рестораны и кафе рядом..."
        )

    try:
        # Ищем пять ближайших заведений.
        places = await place_search_service.find_food_places(
            latitude=float(search_point.latitude),
            longitude=float(search_point.longitude),
            radius_meters=3000,
            limit=5,
        )

        # В заголовке показываем фактическую точку поиска:
        # адрес пребывания или центр выбранного города.
        places_text = format_food_places(
            city_name=str(search_point.title),
            places=places,
        )

        # Формируем пояснение о принципе поиска.
        explanation = (
            location_context_service.build_explanation(
                search_point
            )
        )

        # Показываем координаты фактической точки поиска.
        coordinates_text = (
            "📌 Координаты точки поиска: "
            f"{float(search_point.latitude):.5f}, "
            f"{float(search_point.longitude):.5f}"
        )

        # При наличии адреса показываем действия для него.
        # Иначе оставляем обычную клавиатуру поездки.
        keyboard = (
            stay_location_actions_keyboard
            if search_point.is_stay_location
            else trip_actions_keyboard
        )

        if callback.message:
            await callback.message.answer(
                f"{explanation}\n"
                f"{coordinates_text}\n\n"
                f"{places_text}",
                reply_markup=keyboard,
            )

    except PlaceSearchServiceError as error:
        # Пишем техническую причину в консоль,
        # но пользователю показываем понятное сообщение.
        print(
            "Ошибка поиска ресторанов: "
            f"{type(error).__name__}: {error}"
        )

        if callback.message:
            await callback.message.answer(
                "⚠️ Сейчас не удалось получить список "
                "ресторанов и кафе.\n\n"
                "Попробуйте повторить запрос немного позже.",
                reply_markup=(
                    stay_location_actions_keyboard
                    if search_point.is_stay_location
                    else trip_actions_keyboard
                ),
            )

    except Exception as error:
        # Защищаем обработчик от неожиданных ошибок
        # форматирования или данных контекста.
        print(
            "Неожиданная ошибка показа ресторанов: "
            f"{type(error).__name__}: {error}"
        )

        if callback.message:
            await callback.message.answer(
                "⚠️ Не удалось сформировать список заведений.\n\n"
                "Попробуйте повторить запрос немного позже.",
                reply_markup=(
                    stay_location_actions_keyboard
                    if search_point.is_stay_location
                    else trip_actions_keyboard
                ),
            )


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
