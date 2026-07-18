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
                text="📋 План поездки",
                callback_data="show_trip_plan",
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
                text="🏛 Что посмотреть",
                callback_data="culture_menu",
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

def build_food_places_keyboard(
    is_stay_location: bool,
    has_more: bool = True,
    place_names: list[str] | None = None,
) -> InlineKeyboardMarkup:
    """
    Создаёт клавиатуру под результатами поиска заведений.

    Аргументы:
        is_stay_location:
            True, если поиск выполняется от указанного адреса.

        has_more:
            True, если можно показать следующую порцию заведений.
    """

    rows: list[list[InlineKeyboardButton]] = []

    # Кнопка каждого объекта содержит его название,
    # поэтому пользователю не нужно сопоставлять номера.
    prepared_names = place_names or []

    for index, place_name in enumerate(prepared_names):
        # Telegram ограничивает длину текста кнопки,
        # поэтому слишком длинное название сокращаем.
        short_name = (
            place_name
            if len(place_name) <= 38
            else f"{place_name[:35]}..."
        )

        rows.append(
            [
                InlineKeyboardButton(
                    text=f"➕ {short_name}",
                    callback_data=(
                        f"add_place_to_plan:food:{index}"
                    ),
                )
            ]
        )

    if has_more:
        rows.append(
            [
                InlineKeyboardButton(
                    text="➕ Показать ещё 5",
                    callback_data="show_more_food_places",
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text="🔄 Начать список заново",
                callback_data="show_food_places",
            )
        ]
    )

    # Позволяем сразу перейти от ресторанов
    # к поиску интересных мест.
    rows.append(
        [
            InlineKeyboardButton(
                text="🏛 Что посмотреть",
                callback_data="culture_menu",
            )
        ]
    )

    rows.append(
        [
            InlineKeyboardButton(
                text="✏️ Изменить место поиска",
                callback_data="set_stay_location",
            )
        ]
    )

    if is_stay_location:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🗑 Искать от центра города",
                    callback_data="clear_stay_location",
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text="🧳 Новая командировка",
                callback_data="new_trip",
            )
        ]
    )

    return InlineKeyboardMarkup(
        inline_keyboard=rows
    )

def build_sightseeing_keyboard(
    is_stay_location: bool,
    has_more: bool = True,
    place_names: list[str] | None = None,
) -> InlineKeyboardMarkup:
    """
    Создаёт клавиатуру под списком интересных мест.
    """

    rows: list[list[InlineKeyboardButton]] = []

    # Кнопка каждого объекта содержит его название,
    # поэтому пользователь сразу понимает, что добавляет.
    prepared_names = place_names or []

    for index, place_name in enumerate(prepared_names):
        short_name = (
            place_name
            if len(place_name) <= 38
            else f"{place_name[:35]}..."
        )

        rows.append(
            [
                InlineKeyboardButton(
                    text=f"➕ {short_name}",
                    callback_data=(
                        f"add_place_to_plan:sightseeing:{index}"
                    ),
                )
            ]
        )

    if has_more:
        rows.append(
            [
                InlineKeyboardButton(
                    text="➕ Показать ещё 5",
                    callback_data=(
                        "show_more_sightseeing_places"
                    ),
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text="🔄 Начать список заново",
                callback_data="show_category:sightseeing",
            )
        ]
    )

    rows.append(
        [
            InlineKeyboardButton(
                text="🍽 Рестораны и кафе",
                callback_data="show_food_places",
            )
        ]
    )

    rows.append(
        [
            InlineKeyboardButton(
                text="✏️ Изменить место поиска",
                callback_data="set_stay_location",
            )
        ]
    )

    if is_stay_location:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🗑 Искать от центра города",
                    callback_data="clear_stay_location",
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text="🧳 Новая командировка",
                callback_data="new_trip",
            )
        ]
    )

    return InlineKeyboardMarkup(
        inline_keyboard=rows
    )



trip_plan_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="📋 Посмотреть план",
                callback_data="show_trip_plan",
            )
        ],
        [
            InlineKeyboardButton(
                text="🍽 Рестораны и кафе",
                callback_data="show_food_places",
            ),
            InlineKeyboardButton(
                text="🏛 Что посмотреть",
                callback_data="culture_menu",
            ),
        ],
        [
            InlineKeyboardButton(
                text="🗑 Очистить план",
                callback_data="clear_trip_plan",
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

# Меню выбора культурной категории.
culture_menu_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🏛 Главное рядом",
                callback_data="show_category:sightseeing",
            )
        ],
        [
            InlineKeyboardButton(
                text="🖼 Музеи и галереи",
                callback_data="show_category:museum",
            ),
            InlineKeyboardButton(
                text="🎭 Театры",
                callback_data="show_category:theatre",
            ),
        ],
        [
            InlineKeyboardButton(
                text="🎬 Кинотеатры",
                callback_data="show_category:cinema",
            ),
            InlineKeyboardButton(
                text="🏰 История",
                callback_data="show_category:historic",
            ),
        ],
        [
            InlineKeyboardButton(
                text="🌳 Парки",
                callback_data="show_category:park",
            ),
            InlineKeyboardButton(
                text="🎨 Культура",
                callback_data="show_category:arts",
            ),
        ],
        [
            InlineKeyboardButton(
                text="🚗 Если задержаться на 2 дня",
                callback_data="show_category:day_trip",
            )
        ],
        [
            InlineKeyboardButton(
                text="🍽 Рестораны и кафе",
                callback_data="show_food_places",
            )
        ],
        [
            InlineKeyboardButton(
                text="📋 План поездки",
                callback_data="show_trip_plan",
            )
        ],
    ]
)


def build_culture_places_keyboard(
    category_key: str,
    is_stay_location: bool,
    has_more: bool = True,
    place_names: list[str] | None = None,
) -> InlineKeyboardMarkup:
    """
    Создаёт клавиатуру результатов культурной категории.
    """

    rows: list[list[InlineKeyboardButton]] = []
    prepared_names = place_names or []

    for index, place_name in enumerate(prepared_names):
        short_name = (
            place_name
            if len(place_name) <= 38
            else f"{place_name[:35]}..."
        )

        rows.append(
            [
                InlineKeyboardButton(
                    text=f"➕ {short_name}",
                    callback_data=(
                        f"add_place_to_plan:"
                        f"{category_key}:{index}"
                    ),
                )
            ]
        )

    if has_more:
        rows.append(
            [
                InlineKeyboardButton(
                    text="➕ Показать ещё 5",
                    callback_data=(
                        f"show_more_category:{category_key}"
                    ),
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text="🗂 Другие категории",
                callback_data="culture_menu",
            )
        ]
    )

    rows.append(
        [
            InlineKeyboardButton(
                text="🍽 Рестораны и кафе",
                callback_data="show_food_places",
            ),
            InlineKeyboardButton(
                text="📋 План поездки",
                callback_data="show_trip_plan",
            ),
        ]
    )

    rows.append(
        [
            InlineKeyboardButton(
                text="✏️ Изменить место поиска",
                callback_data="set_stay_location",
            )
        ]
    )

    if is_stay_location:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🗑 Искать от центра города",
                    callback_data="clear_stay_location",
                )
            ]
        )

    return InlineKeyboardMarkup(
        inline_keyboard=rows
    )

