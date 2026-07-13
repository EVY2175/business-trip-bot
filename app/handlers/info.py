"""
=========================================================
Обработчики информационных разделов

Назначение:
Модуль содержит обработчики разделов полезной информации
и настроек пользователя.

Проект:
Business Trip Guide
=========================================================
"""

from aiogram import F, Router
from aiogram.types import CallbackQuery


# Создаём отдельный роутер информационных разделов.
router = Router(name="info")


@router.callback_query(F.data == "info")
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


@router.callback_query(F.data == "settings")
async def settings_handler(
    callback: CallbackQuery,
) -> None:
    """
    Показывает раздел настроек.
    """

    await callback.answer()

    if callback.message:
        await callback.message.answer(
            "Раздел настроек пока находится в разработке."
        )