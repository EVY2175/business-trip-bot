"""
=========================================================
Сервис поездок за город на основе OpenTripMap

Назначение:
Преобразует туристические объекты OpenTripMap во внутренние
модели Place и ранжирует культурно значимые направления.

Проект:
Business Trip Guide
=========================================================
"""

from typing import Any
from zlib import crc32

from app.clients.opentripmap_client import (
    OpenTripMapApiKeyError,
    OpenTripMapClient,
    OpenTripMapNetworkError,
    OpenTripMapResponseError,
)
from app.models.place import Place
from app.services.place_search_service import (
    PlaceSearchNetworkError,
    PlaceSearchResponseError,
    PlacesNotFoundError,
)


class OpenTripMapDayTripService:
    """Поиск вариантов поездки на один-два дня."""

    _MIN_DISTANCE_METERS = 10000

    def __init__(
        self,
        client: OpenTripMapClient,
    ) -> None:
        self._client = client

    @property
    def is_configured(self) -> bool:
        """Показывает готовность интеграции."""

        return self._client.is_configured

    @staticmethod
    def _text(value: Any) -> str:
        """Безопасно преобразует значение в строку."""

        if value is None:
            return ""

        return str(value).strip()

    @classmethod
    def _category(
        cls,
        name: str,
        kinds: str,
    ) -> str:
        """Определяет понятную пользователю категорию."""

        source = f"{name} {kinds}".casefold()

        category_rules = (
            (
                (
                    "monasteries",
                    "religion",
                    "churches",
                    "монастыр",
                    "лавр",
                    "пустын",
                    "скит",
                    "обитель",
                    "свят",
                ),
                "монастырь или святое место",
            ),
            (
                (
                    "craft",
                    "industrial_facilities",
                    "хохлом",
                    "промыс",
                    "ремес",
                    "роспис",
                    "фабрик",
                    "мастер",
                ),
                "центр народных промыслов",
            ),
            (
                (
                    "historic_cities",
                    "historical_places",
                    "городец",
                    "арзамас",
                    "суздаль",
                ),
                "историческое место",
            ),
            (
                ("museums", "museum", "музей"),
                "музей",
            ),
            (
                (
                    "castles",
                    "fortifications",
                    "fort",
                    "крепост",
                    "кремл",
                    "замок",
                ),
                "крепость или замок",
            ),
            (
                (
                    "manors",
                    "palaces",
                    "усадьб",
                    "дворец",
                ),
                "усадьба или дворец",
            ),
            (
                (
                    "natural",
                    "nature_reserves",
                    "lakes",
                    "водопад",
                    "озеро",
                    "заповед",
                ),
                "природная достопримечательность",
            ),
        )

        for keywords, category in category_rules:
            if any(
                keyword in source
                for keyword in keywords
            ):
                return category

        return "достопримечательность"

    @staticmethod
    def _priority_score(
        place: Place,
        source_rate: int,
        kinds: str,
    ) -> int:
        """Рассчитывает внутренний приоритет объекта."""

        category_scores = {
            "монастырь или святое место": 100,
            "центр народных промыслов": 95,
            "историческое место": 90,
            "музей": 80,
            "крепость или замок": 78,
            "усадьба или дворец": 75,
            "природная достопримечательность": 65,
            "достопримечательность": 55,
        }

        score = category_scores.get(
            place.category,
            50,
        )
        score += max(0, min(source_rate, 7)) * 6

        source = (
            f"{place.name} {kinds}"
        ).casefold()

        priority_words = {
            "дивеев": 45,
            "серафим": 35,
            "монастыр": 30,
            "городец": 40,
            "хохлом": 40,
            "семёнов": 35,
            "макарьев": 35,
            "болдино": 35,
            "светлояр": 35,
            "арзамас": 30,
            "промыс": 25,
            "ремес": 20,
        }

        for word, bonus in priority_words.items():
            if word in source:
                score += bonus

        return score

    @classmethod
    def _parse_place(
        cls,
        item: dict[str, Any],
    ) -> tuple[Place, int, str] | None:
        """Преобразует один объект OpenTripMap."""

        name = cls._text(item.get("name"))

        if not name:
            return None

        point = item.get("point")

        if not isinstance(point, dict):
            return None

        try:
            longitude = float(point.get("lon"))
            latitude = float(point.get("lat"))
            distance_meters = round(
                float(item.get("dist"))
            )
        except (TypeError, ValueError):
            return None

        if distance_meters < cls._MIN_DISTANCE_METERS:
            return None

        xid = cls._text(item.get("xid"))

        if not xid:
            xid = f"{name}:{latitude}:{longitude}"

        kinds = cls._text(item.get("kinds"))

        try:
            rate = int(item.get("rate") or 0)
        except (TypeError, ValueError):
            rate = 0

        # Модель проекта ожидает числовой идентификатор.
        # CRC32 создаёт стабильный положительный ID из xid.
        synthetic_id = crc32(
            xid.encode("utf-8")
        )

        place = Place(
            osm_id=synthetic_id,
            osm_type="opentripmap",
            name=name,
            category=cls._category(name, kinds),
            latitude=latitude,
            longitude=longitude,
            address=None,
            cuisine=None,
            opening_hours=None,
            website=None,
            phone=None,
            distance_meters=distance_meters,
        )

        return place, rate, kinds

    async def find_day_trip_places(
        self,
        latitude: float,
        longitude: float,
        radius_meters: int = 150000,
        limit: int = 20,
    ) -> list[Place]:
        """Возвращает лучшие варианты поездки за город."""

        if not 1 <= limit <= 100:
            raise ValueError(
                "Лимит результатов должен быть от 1 до 100."
            )

        # Запрашиваем больше объектов, потому что часть
        # результатов будет удалена и перерассортирована.
        source_limit = min(
            max(limit * 10, 100),
            500,
        )

        try:
            items = await self._client.find_places_by_radius(
                latitude=latitude,
                longitude=longitude,
                radius_meters=radius_meters,
                limit=source_limit,
                minimum_rating=2,
            )
        except OpenTripMapApiKeyError as error:
            raise PlaceSearchResponseError(
                str(error)
            ) from error
        except OpenTripMapNetworkError as error:
            raise PlaceSearchNetworkError(
                str(error)
            ) from error
        except OpenTripMapResponseError as error:
            raise PlaceSearchResponseError(
                str(error)
            ) from error

        parsed: list[tuple[Place, int, str]] = []

        for item in items:
            result = self._parse_place(item)

            if result is not None:
                parsed.append(result)

        # Удаляем дубли по xid-производному ID и названию.
        unique: list[tuple[Place, int, str]] = []
        seen_ids: set[int] = set()
        seen_names: set[str] = set()

        for result in parsed:
            place = result[0]
            normalized_name = place.name.casefold().strip()

            if (
                place.osm_id in seen_ids
                or normalized_name in seen_names
            ):
                continue

            seen_ids.add(place.osm_id)
            seen_names.add(normalized_name)
            unique.append(result)

        unique.sort(
            key=lambda result: (
                -self._priority_score(
                    place=result[0],
                    source_rate=result[1],
                    kinds=result[2],
                ),
                result[0].distance_meters
                if result[0].distance_meters is not None
                else 10**9,
                result[0].name.casefold(),
            )
        )

        places = [
            result[0]
            for result in unique[:limit]
        ]

        if not places:
            raise PlacesNotFoundError(
                "OpenTripMap не нашёл подходящие "
                "варианты поездки за город."
            )

        return places
