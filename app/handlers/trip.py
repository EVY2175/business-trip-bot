"""
=========================================================
Обработчики сценария командировки

Назначение:
Модуль содержит весь диалог создания командировки:
ввод и проверку города, ввод дат, подтверждение,
изменение данных и отмену сценария.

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

from app.keyboards.inline import (
    confirmation_keyboard,
    main_keyboard,
)
from app.services.geocoder import (
    GeocoderError,
    NominatimGeocoder,
)
from app.services.trip_service import (
    CityNotFoundError,
    TripService,
)
from app.states.trip import TripForm
from app.utils.validators import parse_trip_dates


# Загружаем переменные окружения из файла .env.
load_dotenv()


# Создаём геокодер для поиска населённых пунктов
# и получения их координат через Nominatim.
geocoder = NominatimGeocoder(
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


# Создаём сервис командировок.
# Telegram-обработчики обращаются к нему вместо прямой
# работы с внешним API Nominatim.
trip_service = TripService(
    geocoder=geocoder,
)


# Создаём отдельный роутер сценария командировки.
router = Router(name="trip")


@router.callback_query(F.data == "new_trip")
async def new_trip_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Начинает создание новой командировки.

    Очищает старые данные FSM и переводит пользователя
    в состояние ожидания города назначения.
    """

    # Закрываем индикатор ожидания inline-кнопки.
    await callback.answer()

    # Очищаем возможный незавершённый сценарий.
    await state.clear()

    # Переходим к ожиданию названия города.
    await state.set_state(TripForm.waiting_for_city)

    if callback.message:
        await callback.message.answer(
            "Введите город назначения.\n\n"
            "Например: Нижний Новгород"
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
    Проверяет введённый город через TripService.

    При успешном поиске сохраняет название города,
    полное описание, координаты и идентификаторы OSM.
    """

    # Получаем и очищаем пользовательский ввод.
    city_name = message.text.strip()

    try:
        # Ищем город через слой бизнес-логики.
        city = await trip_service.find_city(city_name)

    except ValueError:
        # Такая ошибка возникает при слишком коротком названии.
        await message.answer(
            "Название города слишком короткое.\n\n"
            "Введите минимум два символа."
        )
        return

    except CityNotFoundError:
        # Nominatim не нашёл подходящий населённый пункт.
        await message.answer(
            "❌ Такой город не найден.\n\n"
            "Проверьте написание и попробуйте ещё раз."
        )
        return

    except GeocoderError:
        # Не завершаем сценарий при временной сетевой ошибке.
        await message.answer(
            "⚠️ Сервис поиска городов временно недоступен.\n\n"
            "Попробуйте повторить запрос немного позже."
        )
        return

    # Сохраняем нормализованные сведения о городе.
    # Эти данные позже потребуются погодному сервису,
    # поиску ресторанов и достопримечательностей.
    await state.update_data(
        city=city.name,
        city_display_name=city.display_name,
        latitude=city.latitude,
        longitude=city.longitude,
        osm_id=city.osm_id,
        osm_type=city.osm_type,
    )

    # Переходим к этапу ввода дат.
    await state.set_state(TripForm.waiting_for_dates)

    await message.answer(
        "✅ Город найден.\n\n"
        f"📍 {city.display_name}\n"
        f"📌 Координаты: "
        f"{city.latitude:.5f}, {city.longitude:.5f}\n\n"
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

    # Передаём текст отдельному валидатору дат.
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

    # Сохраняем даты в формате ISO.
    await state.update_data(
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
    )

    # Получаем ранее сохранённые сведения о городе.
    data = await state.get_data()

    city = data["city"]
    city_display_name = data["city_display_name"]
    latitude = data["latitude"]
    longitude = data["longitude"]

    # Переходим к подтверждению данных.
    await state.set_state(
        TripForm.waiting_for_confirmation
    )

    await message.answer(
        "Проверьте данные командировки:\n\n"
        f"📍 Город: {city}\n"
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
    Подтверждает введённые данные командировки.
    """

    await callback.answer()

    # Получаем все данные текущего сценария.
    data = await state.get_data()

    city = data["city"]
    latitude = data["latitude"]
    longitude = data["longitude"]

    # Преобразуем даты из ISO-формата.
    start_date = datetime.strptime(
        data["start_date"],
        "%Y-%m-%d",
    )
    end_date = datetime.strptime(
        data["end_date"],
        "%Y-%m-%d",
    )

    # Очищаем FSM после завершения сценария.
    await state.clear()

    if callback.message:
        await callback.message.answer(
            "✅ Командировка сохранена.\n\n"
            f"📍 {city}\n"
            f"📌 {latitude:.5f}, {longitude:.5f}\n"
            f"📅 {start_date.strftime('%d.%m.%Y')} — "
            f"{end_date.strftime('%d.%m.%Y')}\n\n"
            "Следующим этапом подключим прогноз погоды.",
            reply_markup=main_keyboard,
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

    # Возвращаемся в состояние ожидания города.
    await state.set_state(TripForm.waiting_for_city)

    if callback.message:
        await callback.message.answer(
            "Введите новое название города:"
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

    # Возвращаемся в состояние ожидания дат.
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

    # Удаляем временные данные сценария.
    await state.clear()

    if callback.message:
        await callback.message.answer(
            "Создание командировки отменено.",
            reply_markup=main_keyboard,
        )