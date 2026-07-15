"""
=========================================================
Клавиатура выбора населённого пункта

Назначение:
Формирование inline-кнопок для выбора одного города
из нескольких результатов геокодирования.

Проект:
Business Trip Guide
=========================================================
"""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from app.models.location import CityLocation


def build_city_selection_keyboard(
    candidates: list[CityLocation],
) -> InlineKeyboardMarkup:
    """
    Создаёт клавиатуру выбора населённого пункта.

    Аргументы:
        candidates:
            Список подходящих городов.

    Возвращает:
        Inline-клавиатуру с одной кнопкой на каждый город.
    """

    keyboard: list[list[InlineKeyboardButton]] = []

    for index, candidate in enumerate(candidates):
        # Callback содержит только индекс результата.
        # Полные сведения о городах хранятся в FSM.
        callback_data = f"select_city:{index}"

        # Telegram ограничивает длину текста кнопки.
        label = candidate.selection_label()

        if len(label) > 60:
            label = f"{label[:57]}..."

        keyboard.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=callback_data,
                )
            ]
        )

    # Добавляем кнопку отмены сценария.
    keyboard.append(
        [
            InlineKeyboardButton(
                text="❌ Отменить",
                callback_data="cancel_trip",
            )
        ]
    )

    return InlineKeyboardMarkup(
        inline_keyboard=keyboard
    )