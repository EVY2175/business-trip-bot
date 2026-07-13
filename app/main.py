"""
=========================================================
Главный модуль Telegram-бота

Назначение:
Создание Telegram-бота, подключение роутеров
и запуск приложения.

Проект:
Business Trip Guide
=========================================================
"""

import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

from app.handlers import (
    info_router,
    start_router,
    trip_router,
)


# Загружаем переменные окружения из файла .env.
load_dotenv()


# Получаем токен Telegram-бота.
BOT_TOKEN = os.getenv("BOT_TOKEN")


# Получаем адрес локального SOCKS5-прокси.
# При локальной разработке используется Hiddify.
PROXY_URL = os.getenv("PROXY_URL")


# Создаём главный Dispatcher приложения.
# MemoryStorage подходит для локальной разработки,
# но после перезапуска состояния пользователей очищаются.
dispatcher = Dispatcher(storage=MemoryStorage())


# Подключаем роутеры в определённом порядке.
# Сначала обрабатываем команду /start,
# затем сценарий командировки и информационные разделы.
dispatcher.include_router(start_router)
dispatcher.include_router(trip_router)
dispatcher.include_router(info_router)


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
    # При наличии PROXY_URL запросы Telegram
    # направляются через SOCKS5-прокси Hiddify.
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

    # Запускаем получение обновлений Telegram.
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    # Настраиваем журналирование приложения.
    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        ),
    )

    # Запускаем асинхронную точку входа.
    asyncio.run(main())