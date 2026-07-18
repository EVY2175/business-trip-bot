"""
=========================================================
Интеллектуальное представление городских объектов

Назначение:
Очистка, ранжирование и форматирование культурных мест
перед отправкой пользователю в Telegram.

Проект:
Business Trip Guide
Версия:
0.75
=========================================================
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from app.models.place import Place


@dataclass(frozen=True, slots=True)
class PlacePresentation:
    """Результат оценки городского объекта."""

    place: Place
    score: int
    recommendation: str | None


class PlacePresentationService:
    """
    Очищает, ранжирует и форматирует культурные объекты.

    Сервис не обращается к внешним API и не изменяет Place.
    Он работает с результатами, которые уже вернул
    PlaceSearchService.
    """

    # Слова, по которым объект исключается из категории.
    _STOP_WORDS: Final[dict[str, tuple[str, ...]]] = {
        "theatre": (
            "дом культуры",
            "дворец культуры",
            "культурный центр",
            "центр культуры",
            "арт-кластер",
            "арт кластер",
            "концертный зал",
            "молодёжный центр",
            "молодежный центр",
        ),
        "museum": (
            "выставочный зал",
            "выставочный центр",
            "арт-пространство",
            "арт пространство",
        ),
        "arts": (
            "библиотека",
            "library",
            "дом культуры",
            "дворец культуры",
            "молодёжный центр",
            "молодежный центр",
        ),
    }

    # Базовый вес типа объекта.
    _CATEGORY_SCORES: Final[dict[str, dict[str, int]]] = {
        "theatre": {
            "театр": 70,
        },
        "museum": {
            "музей": 75,
            "галерея": 65,
        },
        "arts": {
            "галерея": 75,
            "центр искусств": 70,
            "культурный центр": 35,
        },
        "historic": {
            "крепость или замок": 100,
            "форт": 95,
            "усадьба": 88,
            "монастырь": 85,
            "святое место": 82,
            "археологический объект": 80,
            "исторические руины": 75,
            "исторический храм": 70,
            "историческое здание": 65,
            "мемориал": 55,
            "памятник": 45,
            "исторический объект": 40,
        },
        "sightseeing": {
            "крепость или замок": 100,
            "достопримечательность": 85,
            "обзорная площадка": 80,
            "музей": 75,
            "исторический объект": 65,
            "историческое здание": 60,
            "исторический храм": 60,
            "памятник": 45,
            "мемориал": 45,
            "театр": 35,
        },
        "cinema": {
            "кинотеатр": 60,
        },
        "park": {
            "природный заповедник": 85,
            "парк": 70,
            "сад": 65,
        },
    }

    # Дополнительные баллы за слова в названии.
    _NAME_BONUSES: Final[dict[str, dict[str, int]]] = {
        "theatre": {
            "опер": 38,
            "балет": 38,
            "драм": 30,
            "музык": 26,
            "кукол": 22,
            "юного зрителя": 20,
            "тюз": 20,
        },
        "museum": {
            "музей-заповедник": 40,
            "музей заповедник": 40,
            "художествен": 30,
            "историческ": 26,
            "краеведческ": 24,
            "дом-музей": 22,
            "дом музей": 22,
        },
        "arts": {
            "современн": 30,
            "галере": 26,
            "выстав": 24,
            "арт-центр": 22,
            "арт центр": 22,
            "центр искусств": 20,
        },
        "historic": {
            "кремл": 55,
            "крепост": 45,
            "замок": 42,
            "цитадел": 40,
            "монастыр": 35,
            "усадьб": 32,
            "археолог": 28,
            "руин": 24,
            "мемориал": 16,
        },
        "sightseeing": {
            "кремл": 55,
            "крепост": 45,
            "замок": 42,
            "набережн": 32,
            "лестниц": 30,
            "канатн": 28,
            "смотров": 26,
            "усадьб": 24,
            "монастыр": 24,
            "музей-заповедник": 32,
        },
        "park": {
            "национальн": 35,
            "заповед": 32,
            "ботаническ": 28,
            "центральн": 12,
        },
    }

    _ICONS: Final[dict[str, str]] = {
        "theatre": "🎭",
        "museum": "🏛",
        "arts": "🎨",
        "historic": "🏰",
        "sightseeing": "📍",
        "cinema": "🎬",
        "park": "🌳",
        "day_trip": "🚗",
    }

    @staticmethod
    def _normalize(value: str | None) -> str:
        """Нормализует строку для сравнений."""

        return (
            (value or "")
            .casefold()
            .replace("ё", "е")
            .strip()
        )

    @classmethod
    def _is_relevant(
        cls,
        category_key: str,
        place: Place,
    ) -> bool:
        """Проверяет соответствие объекта выбранной категории."""

        name = cls._normalize(place.name)
        category = cls._normalize(place.category)

        if not name:
            return False

        stop_words = cls._STOP_WORDS.get(category_key, ())

        if any(word in name for word in stop_words):
            return False

        allowed_categories: dict[str, set[str]] = {
            "theatre": {
                "театр",
            },
            "museum": {
                "музей",
                "галерея",
            },
            "arts": {
                "галерея",
                "центр искусств",
                "культурный центр",
            },
            "cinema": {
                "кинотеатр",
            },
            "park": {
                "парк",
                "сад",
                "природный заповедник",
            },
        }

        allowed = allowed_categories.get(category_key)

        if allowed is None:
            return True

        return category in allowed

    @classmethod
    def _score(
        cls,
        category_key: str,
        place: Place,
    ) -> int:
        """Рассчитывает внутренний приоритет объекта."""

        name = cls._normalize(place.name)
        category = cls._normalize(place.category)

        score = cls._CATEGORY_SCORES.get(
            category_key,
            {},
        ).get(category, 30)

        bonuses = cls._NAME_BONUSES.get(
            category_key,
            {},
        )

        for word, bonus in bonuses.items():
            if word in name:
                score += bonus

        # Заполненная карточка полезнее пользователю.
        if place.address:
            score += 4

        if place.opening_hours:
            score += 3

        if place.website:
            score += 2

        if place.phone:
            score += 1

        return score

    @staticmethod
    def _distance(place: Place) -> int:
        """Возвращает расстояние для безопасной сортировки."""

        if place.distance_meters is None:
            return 10**9

        return place.distance_meters

    @classmethod
    def _recommendation(
        cls,
        category_key: str,
        score: int,
    ) -> str | None:
        """Формирует отметку рекомендации."""

        thresholds = {
            "historic": 105,
            "sightseeing": 105,
            "museum": 100,
            "theatre": 100,
            "arts": 95,
            "park": 100,
        }

        threshold = thresholds.get(category_key, 120)

        if score >= threshold + 20:
            return "🔥 Обязательно посетить"

        if score >= threshold:
            return "⭐ Рекомендуем"

        return None

    @classmethod
    def prepare_places(
        cls,
        category_key: str,
        places: Sequence[Place],
    ) -> list[Place]:
        """
        Очищает и ранжирует список объектов.

        Возвращаются исходные модели Place, поэтому существующее
        добавление объектов в план поездки продолжит работать.
        """

        prepared: list[PlacePresentation] = []
        seen_osm: set[tuple[str, int]] = set()
        seen_names: set[str] = set()

        for place in places:
            osm_key = (
                place.osm_type,
                place.osm_id,
            )
            name_key = cls._normalize(place.name)

            if osm_key in seen_osm:
                continue

            if name_key in seen_names:
                continue

            if not cls._is_relevant(
                category_key=category_key,
                place=place,
            ):
                continue

            seen_osm.add(osm_key)
            seen_names.add(name_key)

            score = cls._score(
                category_key=category_key,
                place=place,
            )

            prepared.append(
                PlacePresentation(
                    place=place,
                    score=score,
                    recommendation=cls._recommendation(
                        category_key=category_key,
                        score=score,
                    ),
                )
            )

        prepared.sort(
            key=lambda item: (
                -item.score,
                cls._distance(item.place),
                cls._normalize(item.place.name),
            )
        )

        return [
            item.place
            for item in prepared
        ]

    @staticmethod
    def _format_distance(
        distance_meters: int | None,
    ) -> str:
        """Форматирует расстояние до объекта."""

        if distance_meters is None:
            return "расстояние не указано"

        if distance_meters < 1000:
            return f"{distance_meters} м"

        return (
            f"{distance_meters / 1000:.1f} км"
            .replace(".", ",")
        )

    @classmethod
    def _format_place_card(
        cls,
        category_key: str,
        place: Place,
        number: int,
    ) -> str:
        """Формирует карточку одного места."""

        score = cls._score(
            category_key=category_key,
            place=place,
        )

        recommendation = cls._recommendation(
            category_key=category_key,
            score=score,
        )

        icon = cls._ICONS.get(
            category_key,
            "📍",
        )

        lines = [
            f"{number}. {icon} {place.name}",
            (
                "📍 Расстояние: "
                f"{cls._format_distance(place.distance_meters)}"
            ),
        ]

        if recommendation:
            lines.append(recommendation)

        if place.category:
            lines.append(
                f"🏷 {place.category.capitalize()}"
            )

        if place.address:
            lines.append(
                f"🏠 {place.address}"
            )

        if place.opening_hours:
            lines.append(
                f"🕒 {place.opening_hours}"
            )

        if place.phone:
            lines.append(
                f"☎️ {place.phone}"
            )

        if place.website:
            lines.append(
                f"🌐 {place.website}"
            )

        map_url = (
            "https://www.openstreetmap.org/"
            f"?mlat={place.latitude:.6f}"
            f"&mlon={place.longitude:.6f}"
            f"#map=17/"
            f"{place.latitude:.6f}/"
            f"{place.longitude:.6f}"
        )

        lines.append(
            f"🗺 Открыть на карте: {map_url}"
        )

        return "\n".join(lines)

    @classmethod
    def format_places(
        cls,
        category_key: str,
        title: str,
        city_name: str,
        places: Sequence[Place],
        empty_message: str,
    ) -> str:
        """Формирует сообщение с карточками объектов."""

        if not places:
            return (
                f"{title}\n\n"
                f"📍 {city_name}\n\n"
                f"{empty_message}"
            )

        cards = [
            cls._format_place_card(
                category_key=category_key,
                place=place,
                number=number,
            )
            for number, place in enumerate(
                places,
                start=1,
            )
        ]

        separator = "\n\n────────────\n\n"

        return (
            f"{title}\n\n"
            f"📍 {city_name}\n\n"
            f"{separator.join(cards)}"
        )