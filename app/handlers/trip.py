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
from datetime import date, datetime

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dotenv import load_dotenv

from app.clients.nominatim_client import NominatimClient
from app.clients.open_meteo_client import OpenMeteoClient
from app.clients.overpass_client import OverpassClient
from app.clients.opentripmap_client import OpenTripMapClient
from app.formatters import (
    format_food_places,
    format_places,
    format_weather_forecast,
)
from app.keyboards.city_selection import (
    build_city_selection_keyboard,
)
from app.keyboards.date_calendar import build_date_calendar
from app.keyboards.inline import (
    build_food_places_keyboard,
    build_sightseeing_keyboard,
    build_culture_places_keyboard,
    confirmation_keyboard,
    culture_menu_keyboard,
    main_keyboard,
    stay_location_actions_keyboard,
    stay_location_input_keyboard,
    trip_actions_keyboard,
    trip_plan_keyboard,
)
from app.models.location import CityLocation
from app.models.place_category import (
    PlaceCategoryConfig,
    get_place_category,
)
from app.models.trip_plan_item import TripPlanItem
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
from app.services.opentripmap_day_trip_service import (
    OpenTripMapDayTripService,
)
from app.services.place_search_service import (
    PlaceSearchService,
    PlaceSearchServiceError,
)
from app.services.trip_plan_service import (
    TripPlanService,
    serialize_place_for_plan,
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


def get_opentripmap_api_key() -> str:
    """
    Возвращает рабочий API-ключ OpenTripMap.

    Пустое значение, маски и шаблонные строки считаются
    отсутствующим ключом. В этом случае раздел day_trip
    работает как заглушка и не обращается к API.
    """

    raw_value = os.getenv("OPENTRIPMAP_API_KEY", "")
    api_key = raw_value.strip().strip('"').strip("'")

    invalid_values = {
        "",
        "***",
        "none",
        "null",
        "undefined",
        "ваш_реальный_api_ключ",
        "вставьте_свой_api_ключ",
        "your_api_key",
        "your_api_key_here",
        "api_key",
    }

    normalized = api_key.casefold()

    if normalized in invalid_values:
        return ""

    # Шаблон из подготовленного env-файла тоже не является ключом.
    if (
        "вставьте" in normalized
        or "ваш" in normalized
        or "your" in normalized
        or "<" in api_key
        or ">" in api_key
    ):
        return ""

    return api_key


OPENTRIPMAP_API_KEY = get_opentripmap_api_key()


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


# Создаём клиент туристических объектов OpenTripMap.
opentripmap_client = OpenTripMapClient(
    api_key=OPENTRIPMAP_API_KEY,
    base_url=os.getenv(
        "OPENTRIPMAP_BASE_URL",
        "https://api.opentripmap.com/0.1",
    ),
    language=os.getenv(
        "OPENTRIPMAP_LANGUAGE",
        "ru",
    ),
    proxy_url=os.getenv("PROXY_URL"),
)


# Создаём отдельный сервис поездок за город.
day_trip_service = OpenTripMapDayTripService(
    client=opentripmap_client,
)


# Создаём сервис выбора точки для рекомендаций.
location_context_service = LocationContextService()

# Создаём сервис плана поездки.
trip_plan_service = TripPlanService()


async def send_start_date_calendar(
    message: Message,
    state: FSMContext,
) -> None:
    """
    Показывает календарь выбора даты начала поездки.
    """

    today = date.today()

    await state.update_data(
        calendar_start_date=None,
    )

    await message.answer(
        "📅 Выберите дату начала командировки:",
        reply_markup=build_date_calendar(
            year=today.year,
            month=today.month,
            mode="start",
        ),
    )


async def send_trip_confirmation(
    message: Message,
    state: FSMContext,
    start_date: datetime,
    end_date: datetime,
) -> None:
    """
    Сохраняет выбранный диапазон и показывает проверку.
    """

    await state.update_data(
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
        calendar_start_date=None,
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
        f"{city.latitude:.5f}, {city.longitude:.5f}"
    )

    await send_start_date_calendar(
        message=message,
        state=state,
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
            f"{selected_city.longitude:.5f}"
        )

        await send_start_date_calendar(
            message=callback.message,
            state=state,
        )


@router.callback_query(F.data == "cal:ignore")
async def calendar_ignore_handler(
    callback: CallbackQuery,
) -> None:
    """
    Обрабатывает нажатие на заголовки и недоступные даты.
    """

    await callback.answer()


@router.callback_query(F.data == "cal:manual")
async def calendar_manual_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Переключает календарь на ручной ввод диапазона.
    """

    await callback.answer()
    await state.set_state(TripForm.waiting_for_dates)

    if callback.message:
        await callback.message.answer(
            "Введите даты командировки в формате:\n"
            "17.07.2026-19.07.2026"
        )


@router.callback_query(F.data.startswith("cal:month:"))
async def calendar_month_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Переключает месяц в календаре.
    """

    await callback.answer()

    parts = (callback.data or "").split(":")

    if len(parts) != 5:
        return

    _, _, mode, year_text, month_text = parts

    try:
        year = int(year_text)
        month = int(month_text)
    except ValueError:
        return

    data = await state.get_data()
    selected_start_text = data.get("calendar_start_date")
    selected_start = None

    if isinstance(selected_start_text, str):
        try:
            selected_start = date.fromisoformat(
                selected_start_text
            )
        except ValueError:
            selected_start = None

    if callback.message:
        await callback.message.edit_reply_markup(
            reply_markup=build_date_calendar(
                year=year,
                month=month,
                mode=mode,
                selected_start=selected_start,
            )
        )


@router.callback_query(F.data.startswith("cal:day:"))
async def calendar_day_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Сохраняет дату начала или завершает выбор диапазона.
    """

    await callback.answer()

    parts = (callback.data or "").split(":", maxsplit=3)

    if len(parts) != 4:
        return

    _, _, mode, date_text = parts

    try:
        selected_date = date.fromisoformat(date_text)
    except ValueError:
        return

    if selected_date < date.today():
        await callback.answer(
            "Нельзя выбрать прошедшую дату.",
            show_alert=True,
        )
        return

    if mode == "start":
        await state.update_data(
            calendar_start_date=selected_date.isoformat(),
        )

        if callback.message:
            await callback.message.edit_text(
                "📅 Дата начала выбрана: "
                f"{selected_date.strftime('%d.%m.%Y')}\n\n"
                "Теперь выберите дату окончания:",
                reply_markup=build_date_calendar(
                    year=selected_date.year,
                    month=selected_date.month,
                    mode="end",
                    selected_start=selected_date,
                ),
            )
        return

    if mode != "end":
        return

    data = await state.get_data()
    start_text = data.get("calendar_start_date")

    if not isinstance(start_text, str):
        if callback.message:
            await send_start_date_calendar(
                message=callback.message,
                state=state,
            )
        return

    try:
        start_selected = date.fromisoformat(start_text)
    except ValueError:
        return

    if selected_date < start_selected:
        await callback.answer(
            "Дата окончания не может быть раньше начала.",
            show_alert=True,
        )
        return

    start_datetime = datetime.combine(
        start_selected,
        datetime.min.time(),
    )
    end_datetime = datetime.combine(
        selected_date,
        datetime.min.time(),
    )

    if callback.message:
        await callback.message.edit_text(
            "✅ Диапазон дат выбран:\n"
            f"📅 {start_selected.strftime('%d.%m.%Y')} — "
            f"{selected_date.strftime('%d.%m.%Y')}"
        )

        await send_trip_confirmation(
            message=callback.message,
            state=state,
            start_date=start_datetime,
            end_date=end_datetime,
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

    await send_trip_confirmation(
        message=message,
        state=state,
        start_date=start_date,
        end_date=end_date,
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


async def _load_places_for_category(
    category: PlaceCategoryConfig,
    latitude: float,
    longitude: float,
    limit: int,
) -> list:
    """
    Загружает объекты нужной категории.

    Здесь сосредоточена единственная точка выбора
    конкретного метода PlaceSearchService.
    """

    if category.key == "food":
        return await place_search_service.find_food_places(
            latitude=latitude,
            longitude=longitude,
            radius_meters=category.radius_meters,
            limit=limit,
        )

    if category.key == "day_trip":
        return await day_trip_service.find_day_trip_places(
            latitude=latitude,
            longitude=longitude,
            radius_meters=category.radius_meters,
            limit=limit,
        )

    if category.key != "food":
        return await place_search_service.find_culture_places(
            category_key=category.key,
            latitude=latitude,
            longitude=longitude,
            radius_meters=category.radius_meters,
            limit=limit,
        )

    raise ValueError(
        f"Поиск категории {category.key} не реализован."
    )


def _build_category_keyboard(
    category_key: str,
    is_stay_location: bool,
    has_more: bool,
    place_names: list[str] | None = None,
):
    """
    Возвращает клавиатуру нужной категории.
    """

    if category_key == "food":
        return build_food_places_keyboard(
            is_stay_location=is_stay_location,
            has_more=has_more,
            place_names=place_names,
        )

    if category_key != "food":
        return build_culture_places_keyboard(
            category_key=category_key,
            is_stay_location=is_stay_location,
            has_more=has_more,
            place_names=place_names,
        )

    return trip_actions_keyboard


async def _send_places_page(
    callback: CallbackQuery,
    state: FSMContext,
    category_key: str,
    offset: int,
) -> None:
    """
    Универсально загружает и отправляет страницу объектов.

    Метод используется ресторанами, достопримечательностями
    и будущими категориями.
    """

    category = get_place_category(category_key)
    page_size = 5
    data = await state.get_data()

    if not data.get("city_display_name"):
        if callback.message:
            await callback.message.answer(
                "Не удалось получить данные последней "
                "командировки.\n\n"
                "Создайте новую командировку.",
                reply_markup=main_keyboard,
            )
        return

    try:
        search_point = (
            location_context_service.get_search_point(data)
        )

    except LocationContextError:
        if callback.message:
            await callback.message.answer(
                "Не удалось определить точку поиска.",
                reply_markup=main_keyboard,
            )
        return

    if callback.message:
        await callback.message.answer(
            category.loading_text
        )

    try:
        requested_limit = offset + page_size

        all_places = await _load_places_for_category(
            category=category,
            latitude=float(search_point.latitude),
            longitude=float(search_point.longitude),
            limit=requested_limit,
        )

        page_places = all_places[
            offset:offset + page_size
        ]

        if not page_places:
            if callback.message:
                await callback.message.answer(
                    "Больше объектов в выбранном радиусе "
                    "не найдено.",
                    reply_markup=_build_category_keyboard(
                        category_key=category.key,
                        is_stay_location=(
                            search_point.is_stay_location
                        ),
                        has_more=False,
                        place_names=[],
                    ),
                )
            return

        places_text = format_places(
            title=category.title,
            city_name=str(search_point.title),
            places=page_places,
            empty_message=category.empty_text,
        )

        explanation = (
            location_context_service.build_explanation(
                search_point
            )
        )

        coordinates_text = (
            "📌 Координаты точки поиска: "
            f"{float(search_point.latitude):.5f}, "
            f"{float(search_point.longitude):.5f}"
        )

        has_more = len(all_places) >= requested_limit

        await state.update_data(
            **{
                category.offset_state_key: (
                    offset + len(page_places)
                ),
                f"current_places_{category.key}": [
                    serialize_place_for_plan(
                        place=place,
                        source_category=category.key,
                    )
                    for place in page_places
                ],
            }
        )

        if callback.message:
            await callback.message.answer(
                f"{explanation}\n"
                f"{coordinates_text}\n\n"
                f"{places_text}",
                reply_markup=_build_category_keyboard(
                    category_key=category.key,
                    is_stay_location=(
                        search_point.is_stay_location
                    ),
                    has_more=has_more,
                    place_names=[
                        place.name
                        for place in page_places
                    ],
                ),
            )

    except PlaceSearchServiceError as error:
        print(
            f"Ошибка поиска категории {category.key}: "
            f"{type(error).__name__}: {error}"
        )

        if callback.message:
            await callback.message.answer(
                category.error_text,
                reply_markup=_build_category_keyboard(
                    category_key=category.key,
                    is_stay_location=(
                        search_point.is_stay_location
                    ),
                    has_more=False,
                    place_names=[],
                ),
            )


async def _show_first_places_page(
    callback: CallbackQuery,
    state: FSMContext,
    category_key: str,
) -> None:
    """
    Начинает просмотр категории с первой страницы.
    """

    category = get_place_category(category_key)

    await state.update_data(
        **{
            category.offset_state_key: 0
        }
    )

    await _send_places_page(
        callback=callback,
        state=state,
        category_key=category.key,
        offset=0,
    )


async def _show_more_places_page(
    callback: CallbackQuery,
    state: FSMContext,
    category_key: str,
) -> None:
    """
    Показывает следующую страницу категории.
    """

    category = get_place_category(category_key)
    data = await state.get_data()

    try:
        offset = int(
            data.get(
                category.offset_state_key,
                0,
            )
        )

    except (TypeError, ValueError):
        offset = 0

    await _send_places_page(
        callback=callback,
        state=state,
        category_key=category.key,
        offset=max(offset, 0),
    )


@router.callback_query(F.data == "culture_menu")
async def culture_menu_handler(
    callback: CallbackQuery,
) -> None:
    """
    Показывает категории культурных объектов.
    """

    await callback.answer()

    if callback.message:
        await callback.message.answer(
            "🏛 Что вы хотите посмотреть?",
            reply_markup=culture_menu_keyboard,
        )


@router.callback_query(
    F.data.startswith("show_category:")
)
async def show_category_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Показывает первую страницу выбранной категории.
    """

    await callback.answer()

    try:
        category_key = callback.data.split(
            ":",
            maxsplit=1,
        )[1]
        get_place_category(category_key)
    except (
        AttributeError,
        IndexError,
        ValueError,
    ):
        return

    if (
        category_key == "day_trip"
        and not day_trip_service.is_configured
    ):
        if callback.message:
            await callback.message.answer(
                "🚧 Сервис «Если задержаться на 2 дня» "
                "находится в разработке.\n\n"
                "Скоро здесь появятся маршруты, исторические "
                "места, монастыри и центры народных промыслов.",
                reply_markup=culture_menu_keyboard,
            )
        return

    await _show_first_places_page(
        callback=callback,
        state=state,
        category_key=category_key,
    )


@router.callback_query(
    F.data.startswith("show_more_category:")
)
async def show_more_category_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Показывает следующую страницу категории.
    """

    await callback.answer()

    try:
        category_key = callback.data.split(
            ":",
            maxsplit=1,
        )[1]
        get_place_category(category_key)
    except (
        AttributeError,
        IndexError,
        ValueError,
    ):
        return

    if (
        category_key == "day_trip"
        and not day_trip_service.is_configured
    ):
        if callback.message:
            await callback.message.answer(
                "🚧 Сервис «Если задержаться на 2 дня» "
                "находится в разработке.\n\n"
                "Скоро здесь появятся маршруты, исторические "
                "места, монастыри и центры народных промыслов.",
                reply_markup=culture_menu_keyboard,
            )
        return

    await _show_more_places_page(
        callback=callback,
        state=state,
        category_key=category_key,
    )


@router.callback_query(F.data == "show_food_places")
async def show_food_places_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Показывает первую страницу ресторанов."""

    await callback.answer()

    await _show_first_places_page(
        callback=callback,
        state=state,
        category_key="food",
    )


@router.callback_query(
    F.data == "show_more_food_places"
)
async def show_more_food_places_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Показывает следующую страницу ресторанов."""

    await callback.answer()

    await _show_more_places_page(
        callback=callback,
        state=state,
        category_key="food",
    )


@router.callback_query(
    F.data == "legacy_show_sightseeing_places"
)
async def show_sightseeing_places_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Показывает первую страницу интересных мест."""

    await callback.answer()

    await _show_first_places_page(
        callback=callback,
        state=state,
        category_key="sightseeing",
    )


@router.callback_query(
    F.data == "legacy_show_more_sightseeing_places"
)
async def show_more_sightseeing_places_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Показывает следующую страницу интересных мест."""

    await callback.answer()

    await _show_more_places_page(
        callback=callback,
        state=state,
        category_key="sightseeing",
    )


@router.callback_query(
    F.data.startswith("add_place_to_plan:")
)
async def add_place_to_plan_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Добавляет выбранное место из текущей страницы
    в план поездки.
    """

    await callback.answer()

    try:
        _, category_key, index_text = (
            callback.data.split(":", maxsplit=2)
        )
        place_index = int(index_text)
    except (
        AttributeError,
        TypeError,
        ValueError,
    ):
        return

    data = await state.get_data()
    raw_places = data.get(
        f"current_places_{category_key}",
        [],
    )

    if (
        not isinstance(raw_places, list)
        or not 0 <= place_index < len(raw_places)
        or not isinstance(raw_places[place_index], dict)
    ):
        if callback.message:
            await callback.message.answer(
                "Список уже устарел. "
                "Откройте категорию заново."
            )
        return

    try:
        item = TripPlanItem.from_dict(
            raw_places[place_index]
        )
    except (
        KeyError,
        TypeError,
        ValueError,
    ):
        if callback.message:
            await callback.message.answer(
                "Не удалось добавить место в план."
            )
        return

    added = await trip_plan_service.add_item(
        state=state,
        item=item,
    )

    if callback.message:
        await callback.message.answer(
            (
                f"✅ Добавлено в план: {item.name}"
                if added
                else f"ℹ️ Уже есть в плане: {item.name}"
            ),
            reply_markup=trip_plan_keyboard,
        )


@router.callback_query(F.data == "show_trip_plan")
async def show_trip_plan_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Показывает выбранные места плана поездки.
    """

    await callback.answer()
    items = await trip_plan_service.get_items(state)

    if not callback.message:
        return

    if not items:
        await callback.message.answer(
            "📋 План поездки пока пуст.\n\n"
            "Добавьте ресторан или интересное место "
            "из результатов поиска.",
            reply_markup=trip_plan_keyboard,
        )
        return

    lines = ["📋 План поездки", ""]

    for number, item in enumerate(items, start=1):
        icon = (
            "🍽"
            if item.source_category == "food"
            else "🏛"
        )

        lines.append(
            f"{number}. {icon} {item.name}"
        )
        lines.append(
            f"   {item.category}"
        )

        if item.address:
            lines.append(
                f"   📍 {item.address}"
            )

        lines.append("")

    await callback.message.answer(
        "\n".join(lines).rstrip(),
        reply_markup=trip_plan_keyboard,
    )


@router.callback_query(F.data == "clear_trip_plan")
async def clear_trip_plan_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Очищает план поездки.
    """

    await callback.answer()
    await trip_plan_service.clear(state)

    if callback.message:
        await callback.message.answer(
            "🗑 План поездки очищен.",
            reply_markup=trip_plan_keyboard,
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
        await send_start_date_calendar(
            message=callback.message,
            state=state,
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
