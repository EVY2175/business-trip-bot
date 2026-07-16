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


# Основные действия после сохранения командировки.
trip_actions_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🍽 Рестораны и кафе рядом",
                callback_data="show_food_places",
            )
        ],
        [
            InlineKeyboardButton(
                text="📍 Изменить место поиска",
                callback_data="set_stay_location",
            )
        ],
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


# Действия после сохранения адреса пребывания.
stay_location_actions_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🍽 Показать рестораны рядом",
                callback_data="show_food_places",
            )
        ],
        [
            InlineKeyboardButton(
                text="✏️ Изменить место поиска",
                callback_data="set_stay_location",
            )
        ],
        [
            InlineKeyboardButton(
                text="🗑 Искать от центра города",
                callback_data="clear_stay_location",
            )
        ],
        [
            InlineKeyboardButton(
                text="🧳 Новая командировка",
                callback_data="new_trip",
            )
        ],
    ]
)


# Клавиатура во время ввода адреса пребывания.
stay_location_input_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="↩️ Отмена",
                callback_data="cancel_stay_location",
            )
        ],
        [
            InlineKeyboardButton(
                text="🗑 Использовать центр города",
                callback_data="clear_stay_location",
            )
        ],
    ]
)
