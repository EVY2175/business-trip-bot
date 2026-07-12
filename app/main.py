import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.filters import CommandStart
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup
from dotenv import load_dotenv


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
PROXY_URL = os.getenv("PROXY_URL")

dispatcher = Dispatcher()


main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🧳 Новая командировка")],
        [
            KeyboardButton(text="📍 Полезная информация"),
            KeyboardButton(text="⚙️ Настройки"),
        ],
    ],
    resize_keyboard=True,
)


@dispatcher.message(CommandStart())
async def start_handler(message: Message) -> None:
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


@dispatcher.message(lambda message: message.text == "🧳 Новая командировка")
async def new_trip_handler(message: Message) -> None:
    await message.answer(
        "Введите город назначения.\n\n"
        "Например: Нижний Новгород"
    )


@dispatcher.message(lambda message: message.text == "📍 Полезная информация")
async def info_handler(message: Message) -> None:
    await message.answer(
        "Здесь будут рекомендации по городам, транспорту, "
        "безопасности и полезные телефоны."
    )


@dispatcher.message(lambda message: message.text == "⚙️ Настройки")
async def settings_handler(message: Message) -> None:
    await message.answer(
        "Раздел настроек пока находится в разработке."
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