"""
=========================================================
Inline-календарь выбора диапазона дат

Назначение:
Клавиатура позволяет выбрать дату начала и окончания
командировки прямо в Telegram без ручного ввода.

Проект:
Business Trip Guide
=========================================================
"""

import calendar
from datetime import date

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)


MONTH_NAMES = (
    "",
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь",
)

WEEKDAY_NAMES = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


def shift_month(
    year: int,
    month: int,
    offset: int,
) -> tuple[int, int]:
    """
    Сдвигает указанный месяц вперёд или назад.
    """

    month_index = year * 12 + month - 1 + offset
    new_year, month_zero_based = divmod(month_index, 12)

    return new_year, month_zero_based + 1


def build_date_calendar(
    year: int,
    month: int,
    mode: str,
    selected_start: date | None = None,
) -> InlineKeyboardMarkup:
    """
    Формирует календарь для выбора начала или окончания.

    mode:
    - start — выбирается дата начала;
    - end — выбирается дата окончания.
    """

    rows: list[list[InlineKeyboardButton]] = []

    previous_year, previous_month = shift_month(
        year,
        month,
        -1,
    )
    next_year, next_month = shift_month(
        year,
        month,
        1,
    )

    rows.append(
        [
            InlineKeyboardButton(
                text="◀️",
                callback_data=(
                    f"cal:month:{mode}:"
                    f"{previous_year}:{previous_month}"
                ),
            ),
            InlineKeyboardButton(
                text=f"{MONTH_NAMES[month]} {year}",
                callback_data="cal:ignore",
            ),
            InlineKeyboardButton(
                text="▶️",
                callback_data=(
                    f"cal:month:{mode}:"
                    f"{next_year}:{next_month}"
                ),
            ),
        ]
    )

    rows.append(
        [
            InlineKeyboardButton(
                text=weekday,
                callback_data="cal:ignore",
            )
            for weekday in WEEKDAY_NAMES
        ]
    )

    today = date.today()
    month_matrix = calendar.monthcalendar(year, month)

    for week in month_matrix:
        week_row: list[InlineKeyboardButton] = []

        for day_number in week:
            if day_number == 0:
                week_row.append(
                    InlineKeyboardButton(
                        text=" ",
                        callback_data="cal:ignore",
                    )
                )
                continue

            current_date = date(
                year,
                month,
                day_number,
            )

            is_disabled = current_date < today

            if (
                mode == "end"
                and selected_start is not None
                and current_date < selected_start
            ):
                is_disabled = True

            if is_disabled:
                text = f"·{day_number}"
                callback_data = "cal:ignore"
            else:
                text = str(day_number)
                callback_data = (
                    f"cal:day:{mode}:"
                    f"{current_date.isoformat()}"
                )

            if (
                selected_start is not None
                and current_date == selected_start
            ):
                text = f"🟢{day_number}"

            week_row.append(
                InlineKeyboardButton(
                    text=text,
                    callback_data=callback_data,
                )
            )

        rows.append(week_row)

    action_row = [
        InlineKeyboardButton(
            text="⌨️ Ввести вручную",
            callback_data="cal:manual",
        ),
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data="cancel_trip",
        ),
    ]

    rows.append(action_row)

    return InlineKeyboardMarkup(
        inline_keyboard=rows
    )
