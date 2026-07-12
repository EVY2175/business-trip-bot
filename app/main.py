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
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dotenv import load_dotenv


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
PROXY_URL = os.getenv("PROXY_URL")


class TripForm(StatesGroup):
    waiting_for_city = State()
    waiting_for_dates = State()
    waiting_for_confirmation = State()


dispatcher = Dispatcher(storage=MemoryStorage())


main_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🧳 Новая командировка",
                callback_data="new_trip",
            )
        ],
        [
            InlineKeyboardButton(
                text="📍 Полезная информация",
                callback_data="info",
            ),
            InlineKeyboardButton(
                text="⚙️ Настройки",
                callback_data="settings",
            ),
        ],
    ]
)


confirmation_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Подтвердить",
                callback_data="confirm_trip",
            ),
            InlineKeyboardButton(
                text="❌ Отменить",
                callback_data="cancel_trip",
            ),
        ],
        [
            InlineKeyboardButton(
                text="✏️ Изменить город",
                callback_data="change_city",
            ),
            InlineKeyboardButton(
                text="📅 Изменить даты",
                callback_data="change_dates",
            ),
        ],
    ]
)


def parse_trip_dates(text: str) -> tuple[datetime, datetime] | None:
    cleaned_text = (
        text.strip()
        .replace("—", "-")
        .replace("–", "-")
        .replace(" ", "")
    )

    match = re.fullmatch(
        r"(\d{2}\.\d{2}\.\d{4})-(\d{2}\.\d{2}\.\d{4})",
        cleaned_text,
    )

    if not match:
        return None

    try:
        start_date = datetime.strptime(match.group(1), "%d.%m.%Y")
        end_date = datetime.strptime(match.group(2), "%d.%m.%Y")
    except ValueError:
        return None

    if end_date < start_date:
        return None

    return start_date, end_date


@dispatcher.message(CommandStart())
async def start_handler(message: Message, state: FSMContext) -> None:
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
    await callback.answer()
    await state.clear()
    await state.set_state(TripForm.waiting_for_city)

    if callback.message:
        await callback.message.answer(
            "Введите город назначения.\n\n"
            "Например: Нижний Новгород"
        )


@dispatcher.message(TripForm.waiting_for_city, F.text)
async def city_handler(message: Message, state: FSMContext) -> None:
    city = message.text.strip()

    if len(city) < 2:
        await message.answer(
            "Название города слишком короткое. Попробуйте ещё раз."
        )
        return

    await state.update_data(city=city)
    await state.set_state(TripForm.waiting_for_dates)

    await message.answer(
        f"📍 Город: {city}\n\n"
        "Введите даты командировки в формате:\n"
        "17.07.2026-19.07.2026"
    )


@dispatcher.message(TripForm.waiting_for_dates, F.text)
async def dates_handler(message: Message, state: FSMContext) -> None:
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

    await state.set_state(TripForm.waiting_for_confirmation)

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
    await callback.answer()

    data = await state.get_data()

    city = data["city"]
    start_date = datetime.strptime(data["start_date"], "%Y-%m-%d")
    end_date = datetime.strptime(data["end_date"], "%Y-%m-%d")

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
    await callback.answer()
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
    await callback.answer()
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
    await callback.answer()
    await state.clear()

    if callback.message:
        await callback.message.answer(
            "Создание командировки отменено.",
            reply_markup=main_keyboard,
        )


@dispatcher.callback_query(F.data == "info")
async def info_handler(callback: CallbackQuery) -> None:
    await callback.answer()

    if callback.message:
        await callback.message.answer(
            "Здесь будут рекомендации по городам, транспорту, "
            "безопасности и полезные телефоны."
        )


@dispatcher.callback_query(F.data == "settings")
async def settings_handler(callback: CallbackQuery) -> None:
    await callback.answer()

    if callback.message:
        await callback.message.answer(
            "Раздел настроек пока находится в разработке."
        )


@dispatcher.message()
async def fallback_handler(message: Message) -> None:
    await message.answer(
        "Не удалось распознать команду.\n\n"
        "Используйте команду /start."
    )


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError(
            "Не найден BOT_TOKEN. Добавьте токен в файл .env."
        )

    session = (
        AiohttpSession(proxy=PROXY_URL)
        if PROXY_URL
        else AiohttpSession()
    )

    bot = Bot(
        token=BOT_TOKEN,
        session=session,
    )

    logging.info(
        "Travel Guide запущен%s",
        f" через прокси {PROXY_URL}" if PROXY_URL else "",
    )

    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    asyncio.run(main())