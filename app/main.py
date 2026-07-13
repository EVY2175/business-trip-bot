"""
=========================================================
Главный модуль Telegram-бота

Назначение:
Запуск Telegram-бота, регистрация обработчиков,
управление состояниями FSM и обработка сценария
создания командировки.

Проект:
Business Trip Guide
=========================================================
"""

import asyncio
import logging
import os
import re
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, Message
from dotenv import load_dotenv

from app.keyboards.inline import (
    confirmation_keyboard,
    main_keyboard,
)


# Загружаем переменные окружения из файла .env.
load_dotenv()


# Получаем токен Telegram-бота.
BOT_TOKEN = os.getenv("BOT_TOKEN")


# Получаем адрес локального SOCKS5-прокси Hiddify.
# Если переменная не указана, бот будет работать напрямую.
PROXY_URL = os.getenv("PROXY_URL")


class TripForm(StatesGroup):
    """
    Набор состояний сценария создания командировки.

    Состояния:
        waiting_for_city:
            ожидание названия города;

        waiting_for_dates:
            ожидание периода поездки;

        waiting_for_confirmation:
            ожидание подтверждения введённых данных.
    """

    waiting_for_city = State()
    waiting_for_dates = State()
    waiting_for_confirmation = State()


# Создаём Dispatcher и подключаем временное хранилище состояний.
# MemoryStorage хранит данные только до перезапуска приложения.
# Позднее его можно заменить на RedisStorage.
dispatcher = Dispatcher(storage=MemoryStorage())


def parse_trip_dates(text: str) -> tuple[datetime, datetime] | None:
    """
    Разбирает введённый пользователем период командировки.

    Поддерживаемый формат:
        17.07.2026-19.07.2026

    Также поддерживаются длинное и короткое тире.

    Аргументы:
        text:
            строка, введённая пользователем.

    Возвращает:
        Кортеж из даты начала и даты окончания.

        Если строка имеет неверный формат или дата окончания
        раньше даты начала, возвращается None.
    """

    # Удаляем пробелы и заменяем разные виды тире
    # на обычный дефис.
    cleaned_text = (
        text.strip()
        .replace("—", "-")
        .replace("–", "-")
        .replace(" ", "")
    )

    # Проверяем соответствие строки ожидаемому формату.
    match = re.fullmatch(
        r"(\d{2}\.\d{2}\.\d{4})-(\d{2}\.\d{2}\.\d{4})",
        cleaned_text,
    )

    if not match:
        return None

    try:
        # Преобразуем текстовые значения в объекты datetime.
        start_date = datetime.strptime(
            match.group(1),
            "%d.%m.%Y",
        )
        end_date = datetime.strptime(
            match.group(2),
            "%d.%m.%Y",
        )

    except ValueError:
        # Сюда попадём, если пользователь ввёл
        # несуществующую дату, например 32.13.2026.
        return None

    # Дата окончания не может быть раньше даты начала.
    if end_date < start_date:
        return None

    return start_date, end_date


@dispatcher.message(CommandStart())
async def start_handler(
    message: Message,
    state: FSMContext,
) -> None:
    """
    Обрабатывает команду /start.

    Очищает незавершённый сценарий пользователя
    и отображает главное меню.
    """

    # Сбрасываем предыдущие состояния пользователя.
    await state.clear()

    await message.answer(
        "👋 Добро пожаловать в Travel Guide!\n\n"
        "Я помогу подготовиться к деловой поездке:\n"
        "• покажу погоду на даты командировки;\n"
        "• подберу рестораны и кафе;\n"
        "• предложу достопримечательности;\n"
        "• найду варианты поездок на дополнительные дни;\n"
        "• сообщу о важных предупреждениях.\n\n"
        "Выберите действие:",
        reply_markup=main_keyboard,
    )


@dispatcher.callback_query(F.data == "new_trip")
async def new_trip_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Начинает сценарий создания новой командировки.
    """

    # Закрываем индикатор ожидания у inline-кнопки.
    await callback.answer()

    # Очищаем возможный незавершённый сценарий.
    await state.clear()

    # Переводим пользователя в состояние ожидания города.
    await state.set_state(TripForm.waiting_for_city)

    if callback.message:
        await callback.message.answer(
            "Введите город назначения.\n\n"
            "Например: Нижний Новгород"
        )


@dispatcher.message(
    TripForm.waiting_for_city,
    F.text,
)
async def city_handler(
    message: Message,
    state: FSMContext,
) -> None:
    """
    Получает название города от пользователя.
    """

    # Удаляем лишние пробелы в начале и конце строки.
    city = message.text.strip()

    # Выполняем минимальную проверку длины названия.
    if len(city) < 2:
        await message.answer(
            "Название города слишком короткое. "
            "Попробуйте ещё раз."
        )
        return

    # Сохраняем город во временном FSM-хранилище.
    await state.update_data(city=city)

    # Переходим к следующему этапу сценария.
    await state.set_state(TripForm.waiting_for_dates)

    await message.answer(
        f"📍 Город: {city}\n\n"
        "Введите даты командировки в формате:\n"
        "17.07.2026-19.07.2026"
    )


@dispatcher.message(
    TripForm.waiting_for_dates,
    F.text,
)
async def dates_handler(
    message: Message,
    state: FSMContext,
) -> None:
    """
    Получает даты поездки и проверяет их корректность.
    """

    # Разбираем введённый период поездки.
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

    # Сохраняем даты в строковом формате ISO.
    # Такой формат удобен для базы данных и внешних API.
    await state.update_data(
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
    )

    # Получаем ранее сохранённые данные сценария.
    data = await state.get_data()
    city = data["city"]

    # Переходим к этапу подтверждения.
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


@dispatcher.callback_query(
    TripForm.waiting_for_confirmation,
    F.data == "confirm_trip",
)
async def confirm_trip_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Подтверждает и завершает создание командировки.
    """

    await callback.answer()

    # Получаем сохранённые данные командировки.
    data = await state.get_data()

    city = data["city"]

    # Преобразуем даты обратно в datetime
    # для удобного отображения пользователю.
    start_date = datetime.strptime(
        data["start_date"],
        "%Y-%m-%d",
    )
    end_date = datetime.strptime(
        data["end_date"],
        "%Y-%m-%d",
    )

    # После подтверждения очищаем FSM-состояние.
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


@dispatcher.callback_query(
    TripForm.waiting_for_confirmation,
    F.data == "change_city",
)
async def change_city_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Возвращает пользователя к редактированию города.
    """

    await callback.answer()

    # Переводим пользователя обратно
    # в состояние ожидания названия города.
    await state.set_state(TripForm.waiting_for_city)

    if callback.message:
        await callback.message.answer(
            "Введите новое название города:"
        )


@dispatcher.callback_query(
    TripForm.waiting_for_confirmation,
    F.data == "change_dates",
)
async def change_dates_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Возвращает пользователя к редактированию дат.
    """

    await callback.answer()

    # Переводим пользователя обратно
    # в состояние ожидания периода поездки.
    await state.set_state(TripForm.waiting_for_dates)

    if callback.message:
        await callback.message.answer(
            "Введите новые даты в формате:\n"
            "17.07.2026-19.07.2026"
        )


@dispatcher.callback_query(F.data == "cancel_trip")
async def cancel_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """
    Отменяет создание командировки.
    """

    await callback.answer()

    # Удаляем все временные данные пользователя.
    await state.clear()

    if callback.message:
        await callback.message.answer(
            "Создание командировки отменено.",
            reply_markup=main_keyboard,
        )


@dispatcher.callback_query(F.data == "info")
async def info_handler(
    callback: CallbackQuery,
) -> None:
    """
    Показывает раздел полезной информации.
    """

    await callback.answer()

    if callback.message:
        await callback.message.answer(
            "Здесь будут рекомендации по городам, "
            "транспорту, безопасности и полезные телефоны."
        )


@dispatcher.callback_query(F.data == "settings")
async def settings_handler(
    callback: CallbackQuery,
) -> None:
    """
    Показывает раздел настроек пользователя.
    """

    await callback.answer()

    if callback.message:
        await callback.message.answer(
            "Раздел настроек пока находится в разработке."
        )


@dispatcher.message()
async def fallback_handler(
    message: Message,
) -> None:
    """
    Обрабатывает сообщения, которые не подошли
    ни под один зарегистрированный обработчик.
    """

    await message.answer(
        "Не удалось распознать команду.\n\n"
        "Используйте команду /start."
    )


async def main() -> None:
    """
    Создаёт сетевую сессию и запускает Telegram-бота.
    """

    # Проверяем наличие обязательного токена.
    if not BOT_TOKEN:
        raise RuntimeError(
            "Не найден BOT_TOKEN. "
            "Добавьте токен в файл .env."
        )

    # Создаём сетевую сессию.
    # При наличии PROXY_URL запросы к Telegram
    # будут отправляться через SOCKS5-прокси Hiddify.
    session = (
        AiohttpSession(proxy=PROXY_URL)
        if PROXY_URL
        else AiohttpSession()
    )

    # Создаём экземпляр Telegram-бота.
    bot = Bot(
        token=BOT_TOKEN,
        session=session,
    )

    logging.info(
        "Travel Guide запущен%s",
        (
            f" через прокси {PROXY_URL}"
            if PROXY_URL
            else ""
        ),
    )

    # Запускаем получение обновлений Telegram
    # через механизм long polling.
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    # Настраиваем единый формат журналирования.
    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        ),
    )

    # Запускаем асинхронную точку входа.
    asyncio.run(main())