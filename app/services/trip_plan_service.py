"""
=========================================================
Сервис плана поездки

Назначение:
Добавление, чтение и очистка выбранных мест
в FSM-контексте командировки.

Проект:
Business Trip Guide
=========================================================
"""

from typing import Any

from aiogram.fsm.context import FSMContext

from app.models.trip_plan_item import TripPlanItem


class TripPlanService:
    """
    Управляет выбранными местами в плане поездки.
    """

    _STATE_KEY = "trip_plan_items"

    async def get_items(
        self,
        state: FSMContext,
    ) -> list[TripPlanItem]:
        """
        Возвращает все сохранённые элементы плана.
        """

        data = await state.get_data()
        raw_items = data.get(self._STATE_KEY, [])

        if not isinstance(raw_items, list):
            return []

        items: list[TripPlanItem] = []

        for raw_item in raw_items:
            if not isinstance(raw_item, dict):
                continue

            try:
                items.append(
                    TripPlanItem.from_dict(raw_item)
                )
            except (
                KeyError,
                TypeError,
                ValueError,
            ):
                continue

        return items

    async def add_item(
        self,
        state: FSMContext,
        item: TripPlanItem,
    ) -> bool:
        """
        Добавляет место в план.

        Возвращает False, если место уже было добавлено.
        """

        items = await self.get_items(state)

        item_key = (
            item.osm_type,
            item.osm_id,
        )

        for existing_item in items:
            existing_key = (
                existing_item.osm_type,
                existing_item.osm_id,
            )

            if existing_key == item_key:
                return False

        items.append(item)

        await state.update_data(
            **{
                self._STATE_KEY: [
                    saved_item.to_dict()
                    for saved_item in items
                ]
            }
        )

        return True

    async def clear(
        self,
        state: FSMContext,
    ) -> None:
        """
        Полностью очищает план поездки.
        """

        data = await state.get_data()
        data.pop(self._STATE_KEY, None)
        await state.set_data(data)


def serialize_place_for_plan(
    place: Any,
    source_category: str,
) -> dict[str, Any]:
    """
    Подготавливает найденное место для временного
    хранения на странице результатов.
    """

    return {
        "osm_id": int(place.osm_id),
        "osm_type": str(place.osm_type),
        "name": str(place.name),
        "category": str(place.category),
        "latitude": float(place.latitude),
        "longitude": float(place.longitude),
        "source_category": source_category,
        "address": place.address,
        "distance_meters": place.distance_meters,
    }
