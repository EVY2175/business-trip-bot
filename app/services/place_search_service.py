"""
=========================================================
Универсальный сервис поиска городских объектов

Назначение:
Преобразование данных Overpass API во внутренние модели
Place, расчёт расстояния, удаление дублей и сортировка.

Для заведений питания применяется внутренняя оценка
полноты карточки. Это не пользовательский рейтинг.

Проект:
Business Trip Guide
=========================================================
"""

from math import asin, cos, radians, sin, sqrt
from typing import Any, Callable

from app.clients.overpass_client import (
    OverpassClient,
    OverpassNetworkError,
    OverpassResponseError,
)
from app.models.place import Place
from app.utils.osm_localization import (
    localize_cuisine,
    localize_opening_hours,
    localize_place_name,
)


class PlaceSearchServiceError(Exception):
    """Базовая ошибка сервиса поиска объектов."""


class PlaceSearchNetworkError(PlaceSearchServiceError):
    """Ошибка подключения к источнику данных."""


class PlaceSearchResponseError(PlaceSearchServiceError):
    """Ошибка или неожиданный формат ответа."""


class PlacesNotFoundError(PlaceSearchServiceError):
    """Подходящие объекты не найдены."""


class PlaceSearchService:
    """Универсальный сервис поиска городских объектов."""

    _EARTH_RADIUS_METERS = 6_371_000

    def __init__(
        self,
        client: OverpassClient,
    ) -> None:
        self._client = client

    @classmethod
    def _calculate_distance(
        cls,
        start_latitude: float,
        start_longitude: float,
        end_latitude: float,
        end_longitude: float,
    ) -> int:
        """Рассчитывает расстояние по прямой в метрах."""

        start_latitude_rad = radians(start_latitude)
        end_latitude_rad = radians(end_latitude)
        latitude_delta = radians(
            end_latitude - start_latitude
        )
        longitude_delta = radians(
            end_longitude - start_longitude
        )

        haversine_value = (
            sin(latitude_delta / 2) ** 2
            + cos(start_latitude_rad)
            * cos(end_latitude_rad)
            * sin(longitude_delta / 2) ** 2
        )

        angular_distance = 2 * asin(
            sqrt(haversine_value)
        )

        return round(
            cls._EARTH_RADIUS_METERS
            * angular_distance
        )

    @staticmethod
    def _extract_coordinates(
        element: dict[str, Any],
    ) -> tuple[float, float] | None:
        """Извлекает координаты node, way или relation."""

        latitude = element.get("lat")
        longitude = element.get("lon")

        if latitude is None or longitude is None:
            center = element.get("center")

            if isinstance(center, dict):
                latitude = center.get("lat")
                longitude = center.get("lon")

        try:
            parsed_latitude = float(latitude)
            parsed_longitude = float(longitude)
        except (TypeError, ValueError):
            return None

        if not -90 <= parsed_latitude <= 90:
            return None

        if not -180 <= parsed_longitude <= 180:
            return None

        return parsed_latitude, parsed_longitude

    @staticmethod
    def _normalize_optional_text(
        value: Any,
    ) -> str | None:
        """Преобразует значение в непустую строку."""

        if value is None:
            return None

        normalized = str(value).strip()
        return normalized or None

    @classmethod
    def _normalize_cuisine(
        cls,
        value: Any,
    ) -> str | None:
        """Подготавливает перечень кухонь."""

        normalized = cls._normalize_optional_text(value)

        if normalized is None:
            return None

        parts = [
            part.strip()
            for part in normalized.replace(
                ";",
                ",",
            ).split(",")
            if part.strip()
        ]

        return ", ".join(parts) if parts else None

    @staticmethod
    def _build_address(
        tags: dict[str, Any],
    ) -> str | None:
        """Формирует адрес из тегов OpenStreetMap."""

        street = tags.get("addr:street")
        house_number = tags.get("addr:housenumber")
        city = tags.get("addr:city")
        postcode = tags.get("addr:postcode")

        parts: list[str] = []

        if street:
            street_text = str(street).strip()

            if house_number:
                street_text = (
                    f"{street_text}, "
                    f"{str(house_number).strip()}"
                )

            parts.append(street_text)

        elif house_number:
            parts.append(
                str(house_number).strip()
            )

        if city:
            parts.append(str(city).strip())

        if postcode:
            parts.append(str(postcode).strip())

        prepared = [
            part
            for part in parts
            if part
        ]

        return ", ".join(prepared) if prepared else None

    @staticmethod
    def _food_category(
        tags: dict[str, Any],
    ) -> str | None:
        """Определяет категорию заведения питания."""

        amenity = str(
            tags.get("amenity") or ""
        ).strip()

        categories = {
            "restaurant": "ресторан",
            "cafe": "кафе",
            "fast_food": "быстрое питание",
            "bar": "бар",
            "pub": "паб",
        }

        return categories.get(amenity)

    @staticmethod
    def _sightseeing_category(
        tags: dict[str, Any],
    ) -> str | None:
        """Определяет категорию интересного места."""

        tourism = str(
            tags.get("tourism") or ""
        ).strip()

        historic = str(
            tags.get("historic") or ""
        ).strip()

        amenity = str(
            tags.get("amenity") or ""
        ).strip()

        tourism_categories = {
            "attraction": "достопримечательность",
            "museum": "музей",
            "gallery": "галерея",
            "viewpoint": "обзорная площадка",
        }

        historic_categories = {
            "monument": "памятник",
            "memorial": "мемориал",
            "castle": "крепость или замок",
            "fort": "форт",
            "ruins": "исторические руины",
            "archaeological_site": "археологический объект",
            "church": "исторический храм",
            "building": "историческое здание",
        }

        if tourism in tourism_categories:
            return tourism_categories[tourism]

        if historic:
            return historic_categories.get(
                historic,
                "исторический объект",
            )

        if amenity == "theatre":
            return "театр"

        return None

    @classmethod
    def _parse_place(
        cls,
        element: dict[str, Any],
        origin_latitude: float,
        origin_longitude: float,
        category_resolver: Callable[
            [dict[str, Any]],
            str | None,
        ],
    ) -> Place | None:
        """Преобразует элемент Overpass в модель Place."""

        tags = element.get("tags")

        if not isinstance(tags, dict):
            return None

        # Используем русское название из OSM,
        # словарь брендов или транслитерацию.
        name = localize_place_name(tags)

        if name is None:
            return None

        category = category_resolver(tags)

        if category is None:
            return None

        coordinates = cls._extract_coordinates(
            element
        )

        if coordinates is None:
            return None

        latitude, longitude = coordinates

        try:
            osm_id = int(element.get("id"))
        except (TypeError, ValueError):
            return None

        osm_type = element.get("type")

        if osm_type not in {
            "node",
            "way",
            "relation",
        }:
            return None

        phone = (
            cls._normalize_optional_text(
                tags.get("phone")
            )
            or cls._normalize_optional_text(
                tags.get("contact:phone")
            )
        )

        website = (
            cls._normalize_optional_text(
                tags.get("website")
            )
            or cls._normalize_optional_text(
                tags.get("contact:website")
            )
        )

        distance_meters = cls._calculate_distance(
            start_latitude=origin_latitude,
            start_longitude=origin_longitude,
            end_latitude=latitude,
            end_longitude=longitude,
        )

        return Place(
            osm_id=osm_id,
            osm_type=str(osm_type),
            name=name,
            category=category,
            latitude=latitude,
            longitude=longitude,
            address=cls._build_address(tags),
            cuisine=localize_cuisine(
                tags.get("cuisine")
            ),
            opening_hours=localize_opening_hours(
                tags.get("opening_hours")
            ),
            website=website,
            phone=phone,
            distance_meters=distance_meters,
        )

    @staticmethod
    def _remove_duplicates(
        places: list[Place],
    ) -> list[Place]:
        """Удаляет дубли результатов."""

        unique: list[Place] = []
        seen_osm: set[tuple[str, int]] = set()
        seen_content: set[
            tuple[str, float, float]
        ] = set()

        for place in places:
            osm_key = (
                place.osm_type,
                place.osm_id,
            )
            content_key = (
                place.name.casefold().strip(),
                round(place.latitude, 5),
                round(place.longitude, 5),
            )

            if osm_key in seen_osm:
                continue

            if content_key in seen_content:
                continue

            seen_osm.add(osm_key)
            seen_content.add(content_key)
            unique.append(place)

        return unique

    @staticmethod
    def _quality_score(
        place: Place,
    ) -> int:
        """
        Рассчитывает внутреннюю оценку полноты карточки.

        Это не рейтинг посетителей.
        """

        score = 0

        if place.address:
            score += 1

        if place.cuisine:
            score += 1

        if place.opening_hours:
            score += 1

        if place.phone:
            score += 1

        if place.website:
            score += 1

        return score

    @classmethod
    def _sort_food_places(
        cls,
        places: list[Place],
    ) -> None:
        """
        Сортирует заведения по качеству карточки
        и расстоянию.

        Близость остаётся важной: оценка применяется
        как мягкий приоритет, а не заменяет расстояние.
        """

        places.sort(
            key=lambda place: (
                -cls._quality_score(place),
                place.distance_meters
                if place.distance_meters is not None
                else float("inf"),
                place.name.casefold(),
            )
        )

    @staticmethod
    def _sort_by_distance(
        places: list[Place],
    ) -> None:
        """Сортирует объекты по расстоянию."""

        places.sort(
            key=lambda place: (
                place.distance_meters
                if place.distance_meters is not None
                else float("inf"),
                place.name.casefold(),
            )
        )

    async def _find_places(
        self,
        latitude: float,
        longitude: float,
        limit: int,
        fetcher: Callable[..., Any],
        category_resolver: Callable[
            [dict[str, Any]],
            str | None,
        ],
        empty_message: str,
        radius_meters: int,
        use_quality_sort: bool,
        min_distance_meters: int = 0,
        place_sort_key: Callable[
            [Place],
            tuple[Any, ...],
        ] | None = None,
    ) -> list[Place]:
        """Общий механизм поиска объектов."""

        if not 1 <= limit <= 100:
            raise ValueError(
                "Лимит результатов должен находиться "
                "в диапазоне от 1 до 100."
            )

        overpass_limit = min(
            max(limit * 6, 60),
            500,
        )

        try:
            payload = await fetcher(
                latitude=latitude,
                longitude=longitude,
                radius_meters=radius_meters,
                limit=overpass_limit,
            )

        except OverpassNetworkError as error:
            raise PlaceSearchNetworkError(
                str(error)
            ) from error

        except OverpassResponseError as error:
            raise PlaceSearchResponseError(
                str(error)
            ) from error

        elements = payload.get("elements")

        if not isinstance(elements, list):
            raise PlaceSearchResponseError(
                "В ответе отсутствует список объектов."
            )

        places: list[Place] = []

        for element in elements:
            if not isinstance(element, dict):
                continue

            place = self._parse_place(
                element=element,
                origin_latitude=latitude,
                origin_longitude=longitude,
                category_resolver=category_resolver,
            )

            if place is not None:
                places.append(place)

        unique_places = self._remove_duplicates(
            places
        )

        if place_sort_key is not None:
            unique_places.sort(
                key=place_sort_key
            )
        elif use_quality_sort:
            self._sort_food_places(unique_places)
        else:
            self._sort_by_distance(unique_places)

        # Для поездок за город сначала исключаем
        # слишком близкие объекты, и только затем
        # применяем пользовательский лимит.
        filtered_places = [
            place
            for place in unique_places
            if (
                place.distance_meters is not None
                and place.distance_meters
                >= min_distance_meters
            )
        ]

        result = filtered_places[:limit]

        if not result:
            raise PlacesNotFoundError(
                empty_message
            )

        return result

    async def find_food_places(
        self,
        latitude: float,
        longitude: float,
        radius_meters: int = 3000,
        limit: int = 20,
    ) -> list[Place]:
        """Ищет рекомендуемые заведения питания."""

        return await self._find_places(
            latitude=latitude,
            longitude=longitude,
            radius_meters=radius_meters,
            limit=limit,
            fetcher=self._client.find_food_places,
            category_resolver=self._food_category,
            empty_message=(
                "Рестораны и кафе поблизости не найдены."
            ),
            use_quality_sort=True,
        )

    @staticmethod
    def _culture_category(
        category_key: str,
        tags: dict[str, Any],
    ) -> str | None:
        """
        Определяет русскую категорию культурного объекта.
        """

        tourism = str(tags.get("tourism") or "").strip()
        amenity = str(tags.get("amenity") or "").strip()
        leisure = str(tags.get("leisure") or "").strip()
        historic = str(tags.get("historic") or "").strip()
        place = str(tags.get("place") or "").strip()
        name = str(
            tags.get("name:ru")
            or tags.get("name")
            or ""
        ).casefold()
        religion = str(tags.get("religion") or "").strip()
        denomination = str(
            tags.get("denomination") or ""
        ).strip()
        craft = str(tags.get("craft") or "").strip()

        if amenity == "cinema":
            return "кинотеатр"

        if amenity == "theatre":
            return "театр"

        if amenity == "arts_centre":
            return "центр искусств"

        if amenity == "library":
            return "библиотека"

        if amenity == "community_centre":
            return "культурный центр"

        if tourism == "museum":
            return "музей"

        if tourism == "gallery":
            return "галерея"

        if tourism == "viewpoint":
            return "обзорная площадка"

        if tourism == "attraction":
            return "достопримечательность"

        if leisure == "park":
            return "парк"

        if leisure == "garden":
            return "сад"

        if leisure == "nature_reserve":
            return "природный заповедник"

        if historic:
            historic_names = {
                "monument": "памятник",
                "memorial": "мемориал",
                "castle": "крепость или замок",
                "fort": "форт",
                "ruins": "исторические руины",
                "archaeological_site": (
                    "археологический объект"
                ),
                "church": "исторический храм",
                "monastery": "монастырь",
                "religious": "святое место",
                "manor": "усадьба",
                "building": "историческое здание",
            }
            return historic_names.get(
                historic,
                "исторический объект",
            )

        if category_key == "day_trip":
            religious_words = (
                "монастыр",
                "пустын",
                "лавр",
                "скит",
                "свят",
                "собор",
                "храм",
                "церков",
                "обитель",
                "источник",
            )
            craft_words = (
                "промыс",
                "ремес",
                "хохлом",
                "городецк",
                "гжель",
                "фабрика",
                "мастер",
                "роспис",
                "игрушк",
                "керамик",
                "музей",
            )

            if (
                historic == "monastery"
                or amenity == "monastery"
                or "monastery" in denomination
                or (
                    amenity == "place_of_worship"
                    and any(
                        word in name
                        for word in religious_words
                    )
                )
                or any(
                    word in name
                    for word in religious_words
                )
            ):
                return "монастырь или святое место"

            if (
                craft
                or any(
                    word in name
                    for word in craft_words
                )
            ):
                return "центр народных промыслов"

            if place:
                return {
                    "town": "исторический город",
                    "village": (
                        "интересный населённый пункт"
                    ),
                }.get(place)

        return None

    @staticmethod
    def _day_trip_sort_key(
        place: Place,
    ) -> tuple[int, int, str]:
        """
        Сортирует варианты поездки по культурной значимости.

        Сначала показываются монастыри, святые места,
        центры народных промыслов, исторические города
        и музеи. Расстояние используется вторым критерием.
        """

        category = place.category.casefold()
        name = place.name.casefold()

        score = 0

        category_scores = {
            "монастырь или святое место": 100,
            "монастырь": 100,
            "святое место": 95,
            "центр народных промыслов": 90,
            "исторический город": 85,
            "музей": 80,
            "усадьба": 75,
            "крепость или замок": 75,
            "археологический объект": 70,
            "исторический объект": 65,
            "достопримечательность": 60,
            "природный заповедник": 45,
            "обзорная площадка": 35,
        }

        score += category_scores.get(
            category,
            30,
        )

        # Дополнительный приоритет известных типов мест.
        priority_words = {
            "монастыр": 35,
            "дивеев": 35,
            "серафим": 30,
            "пустын": 30,
            "свят": 25,
            "обитель": 25,
            "городец": 30,
            "хохлом": 30,
            "промыс": 25,
            "ремес": 20,
            "роспис": 20,
            "музей": 15,
            "усадьб": 15,
            "кремл": 15,
        }

        for word, bonus in priority_words.items():
            if word in name:
                score += bonus

        distance = (
            place.distance_meters
            if place.distance_meters is not None
            else 10**9
        )

        return (
            -score,
            distance,
            name,
        )


    async def find_culture_places(
        self,
        category_key: str,
        latitude: float,
        longitude: float,
        radius_meters: int,
        limit: int = 20,
    ) -> list[Place]:
        """
        Ищет культурные объекты заданной категории.
        """

        async def fetcher(**kwargs: Any) -> dict[str, Any]:
            return await self._client.find_culture_places(
                category_key=category_key,
                **kwargs,
            )

        def resolver(
            tags: dict[str, Any],
        ) -> str | None:
            return self._culture_category(
                category_key,
                tags,
            )

        return await self._find_places(
            latitude=latitude,
            longitude=longitude,
            radius_meters=radius_meters,
            limit=limit,
            fetcher=fetcher,
            category_resolver=resolver,
            empty_message=(
                "Подходящие места за городом не найдены."
                if category_key == "day_trip"
                else "Подходящие культурные объекты не найдены."
            ),
            use_quality_sort=False,
            min_distance_meters=(
                10000
                if category_key == "day_trip"
                else 0
            ),
            place_sort_key=(
                self._day_trip_sort_key
                if category_key == "day_trip"
                else None
            ),
        )


    async def find_sightseeing_places(
        self,
        latitude: float,
        longitude: float,
        radius_meters: int = 5000,
        limit: int = 20,
    ) -> list[Place]:
        """Ищет достопримечательности и культурные объекты."""

        return await self._find_places(
            latitude=latitude,
            longitude=longitude,
            radius_meters=radius_meters,
            limit=limit,
            fetcher=self._client.find_sightseeing_places,
            category_resolver=self._sightseeing_category,
            empty_message=(
                "Интересные места поблизости не найдены."
            ),
            use_quality_sort=False,
        )
