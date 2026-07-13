"""
=========================================================
Обработчик команды /start

Назначение:
Модуль отвечает за запуск диалога с пользователем,
очистку незавершённых состояний FSM и показ главного меню.

Проект:
Business Trip Guide
=========================================================
"""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.keyboards.inline import main_keyboard


# Router объединяет обработчики одного функционального раздела.
# Позднее он будет подключён к главному Dispatcher.
router = Router(name="start")


@router.message(CommandStart())
async def start_handler(
    message: Message,
    state: FSMContext,
) -> None:
    """
    Обрабатывает команду /start.

    Действия:
        1. Очищает незавершённый сценарий пользователя.
        2. Отправляет приветственное сообщение.
        3. Показывает главное меню.
    """

    # Удаляем предыдущие состояния и временные данные FSM.
    await state.clear()

    # Отправляем приветствие и inline-клавиатуру.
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