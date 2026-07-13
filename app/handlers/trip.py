"""
=========================================================
Обработчики сценария командировки

Назначение:
Модуль содержит весь диалог создания командировки:
ввод города, ввод дат, подтверждение, изменение данных
и отмену сценария.

Проект:
Business Trip Guide
=========================================================
"""

from datetime import datetime

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.keyboards.inline import (
    confirmation_keyboard,
    main_keyboard,
)
from app.states.trip import TripForm
from app.utils.validators import parse_trip_dates


# Создаём отдельный роутер для сценария командировки.
# Он будет подключён к главному Dispatcher в app/main.py.
router = Router(name="trip")


@router.callback_query(F.data == "new_trip")
async def new_trip_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Начинает создание новой командировки.

    Действия:
        1. Закрывает индикатор ожидания кнопки.
        2. Очищает старые данные FSM.
        3. Переводит пользователя в состояние ввода города.
    """

    # Подтверждаем получение callback-запроса.
    await callback.answer()

    # Очищаем незавершённый сценарий пользователя.
    await state.clear()

    # Устанавливаем состояние ожидания города.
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
    Обрабатывает введённое название города.
    """

    # Удаляем лишние пробелы.
    city = message.text.strip()

    # Выполняем минимальную проверку названия.
    if len(city) < 2:
        await message.answer(
            "Название города слишком короткое. "
            "Попробуйте ещё раз."
        )
        return

    # Сохраняем город во временном FSM-хранилище.
    await state.update_data(city=city)

    # Переходим к вводу дат.
    await state.set_state(TripForm.waiting_for_dates)

    await message.answer(
        f"📍 Город: {city}\n\n"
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

    # Передаём текст в отдельный валидатор.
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

    # Получаем ранее сохранённый город.
    data = await state.get_data()
    city = data["city"]

    # Переходим к подтверждению.
    await state.set_state(
        TripForm.waiting_for_confirmation
    )

    await message.answer(
        "Проверьте данные командировки:\n\n"
        f"📍 Город: {city}\n"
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

    # Получаем данные сценария.
    data = await state.get_data()

    city = data["city"]

    # Преобразуем строки ISO обратно в datetime.
    start_date = datetime.strptime(
        data["start_date"],
        "%Y-%m-%d",
    )
    end_date = datetime.strptime(
        data["end_date"],
        "%Y-%m-%d",
    )

    # Завершаем сценарий и очищаем FSM.
    await state.clear()

    if callback.message:
        await callback.message.answer(
            "✅ Командировка сохранена.\n\n"
            f"📍 {city}\n"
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

    # Возвращаем пользователя к состоянию ввода города.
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

    # Возвращаем пользователя к состоянию ввода дат.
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

    # Удаляем все временные данные сценария.
    await state.clear()

    if callback.message:
        await callback.message.answer(
            "Создание командировки отменено.",
            reply_markup=main_keyboard,
        )