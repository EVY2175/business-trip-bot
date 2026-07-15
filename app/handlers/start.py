"""
=========================================================
Обработчик команды /start

Назначение:
Запускает диалог с пользователем,
очищает состояние FSM
и отображает главное меню.

Проект:
Business Trip Guide
=========================================================
"""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.keyboards.inline import main_keyboard
from app.messages.start import welcome_message


# Создаём роутер стартового экрана.
router = Router(name="start")


@router.message(CommandStart())
async def start_handler(
    message: Message,
    state: FSMContext,
) -> None:
    """
    Обрабатывает команду /start.

    Очищает предыдущее состояние пользователя
    и отображает главное меню.
    """

    # Удаляем незавершённые состояния FSM.
    await state.clear()

    # Отправляем приветственное сообщение.
    await message.answer(
        welcome_message(),
        reply_markup=main_keyboard,
    )