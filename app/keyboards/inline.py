"""
=========================================================
Inline-клавиатуры Telegram-бота

Назначение:
Модуль содержит inline-клавиатуры, которые отображаются
непосредственно под сообщениями Telegram.

Проект:
Business Trip Guide
=========================================================
"""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


# Главное меню Telegram-бота.
# Отображается после команды /start, отмены сценария
# и успешного сохранения командировки.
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


# Клавиатура подтверждения введённых данных командировки.
# Пользователь может подтвердить данные, отменить создание
# командировки или вернуться к редактированию города и дат.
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