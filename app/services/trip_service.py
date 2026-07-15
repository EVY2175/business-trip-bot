"""
=========================================================
Сервис управления командировками

Назначение:
Модуль содержит бизнес-логику поиска населённых пунктов,
разбора пользовательского запроса, выбора подходящего
города и создания черновика командировки.

Сервис не зависит от Telegram и может использоваться
в Telegram-боте, веб-приложении, REST API и тестах.

Проект:
Business Trip Guide
=========================================================
"""

from datetime import date, datetime

from app.models.location import CityLocation
from app.models.trip import TripDraft
from app.services.city_search_service import CitySearchService


class TripServiceError(Exception):
    """
    Базовая ошибка сервиса командировок.
    """


class CityNotFoundError(TripServiceError):
    """
    Ошибка, возникающая, если подходящий город не найден.
    """


class CityAmbiguousError(TripServiceError):
    """
    Ошибка, возникающая при наличии нескольких
    подходящих населённых пунктов.
    """

    def __init__(
        self,
        query: str,
        candidates: list[CityLocation],
    ) -> None:
        """
        Сохраняет исходный запрос и найденные варианты.

        Аргументы:
            query:
                Строка, введённая пользователем.

            candidates:
                Список подходящих населённых пунктов.
        """

        self.query = query
        self.candidates = candidates

        super().__init__(
            f"Для запроса «{query}» найдено "
            f"несколько населённых пунктов."
        )


class InvalidTripDatesError(TripServiceError):
    """
    Ошибка некорректного периода командировки.
    """


class TripService:
    """
    Сервис подготовки и проверки данных командировки.

    Отвечает за:
        • разбор города и страны из пользовательского ввода;
        • международный поиск населённых пунктов;
        • поиск по альтернативным названиям;
        • нормализацию названий;
        • нечёткое сравнение через RapidFuzz;
        • выявление неоднозначных результатов;
        • проверку дат поездки;
        • создание объекта TripDraft.
    """

    # Минимальная допустимая оценка похожести названия.
    _MIN_MATCH_SCORE = 82.0

    # Минимальная разница между первым и вторым результатом,
    # при которой первый вариант можно выбрать автоматически.
    _MIN_SCORE_GAP = 8.0

    # Максимальное число вариантов для показа пользователю.
    _MAX_CANDIDATES = 5

    def __init__(
            self,
            city_search_service: CitySearchService,
    ) -> None:
        """
        Создаёт сервис управления командировками.

        Аргументы:
            city_search_service:
                Сервис международного поиска
                и выбора населённых пунктов.
        """

        # TripService не выполняет поиск самостоятельно.
        # Вся логика геокодирования и ранжирования
        # передаётся отдельному CitySearchService.
        self._city_search_service = city_search_service

    @staticmethod
    def _normalize_name(name: str) -> str:
        """
        Нормализует название для сравнения.

        Выполняет:
            • приведение Unicode к единой форме;
            • перевод в нижний регистр;
            • замену «ё» на «е»;
            • замену дефисов и тире пробелами;
            • удаление пунктуации;
            • удаление лишних пробелов.
        """

        normalized = unicodedata.normalize(
            "NFKC",
            name,
        )

        normalized = normalized.casefold().replace(
            "ё",
            "е",
        )

        normalized = re.sub(
            r"[-‐-‒–—―]+",
            " ",
            normalized,
        )

        normalized = re.sub(
            r"[^\w\s]",
            " ",
            normalized,
            flags=re.UNICODE,
        )

        normalized = re.sub(
            r"\s+",
            " ",
            normalized,
        ).strip()

        return normalized

    @classmethod
    def _calculate_match_score(
        cls,
        query: str,
        location: CityLocation,
    ) -> float:
        """
        Рассчитывает степень соответствия города запросу.

        Возвращает:
            Оценку от 0 до 100.
        """

        normalized_query = cls._normalize_name(query)
        normalized_name = cls._normalize_name(
            location.name
        )
        normalized_display_name = cls._normalize_name(
            location.display_name
        )

        # Полное совпадение краткого названия.
        if normalized_query == normalized_name:
            return 100.0

        # Нечёткое сравнение кратких названий.
        name_score = float(
            fuzz.WRatio(
                normalized_query,
                normalized_name,
            )
        )

        # Полное адресное название используется
        # как дополнительный признак.
        display_score = float(
            fuzz.partial_ratio(
                normalized_query,
                normalized_display_name,
            )
        )

        return max(
            name_score,
            display_score * 0.9,
        )

    @staticmethod
    def _remove_duplicates(
        locations: list[CityLocation],
    ) -> list[CityLocation]:
        """
        Удаляет повторяющиеся результаты Nominatim.

        Уникальность определяется по типу объекта
        и идентификатору OpenStreetMap.
        """

        unique_locations: list[CityLocation] = []
        seen_keys: set[tuple[str, int]] = set()

        for location in locations:
            key = (
                location.osm_type,
                location.osm_id,
            )

            if key in seen_keys:
                continue

            seen_keys.add(key)
            unique_locations.append(location)

        return unique_locations

    async def search_cities(
            self,
            city_name: str,
            country_code: str | None = None,
            limit: int = 10,
    ) -> list[CityLocation]:
        """
        Возвращает список подходящих населённых пунктов.

        Логика поиска находится в CitySearchService.
        """

        return await self._city_search_service.search_cities(
            query=city_name,
            country_code=country_code,
            limit=limit,
        )

    async def find_city(
            self,
            city_name: str,
            country_code: str | None = None,
    ) -> CityLocation:
        """
        Возвращает один однозначно выбранный населённый пункт.

        Вся логика поиска, фильтрации и разрешения
        неоднозначных результатов находится
        в CitySearchService.
        """

        return await self._city_search_service.find_city(
            query=city_name,
            country_code=country_code,
        )
    @staticmethod
    def _to_date(
        value: date | datetime,
    ) -> date:
        """
        Преобразует datetime в date.

        Сохраняет совместимость со старыми тестами.
        """

        if isinstance(value, datetime):
            return value.date()

        return value

    def create_trip_draft(
        self,
        city: CityLocation,
        start_date: date | datetime,
        end_date: date | datetime,
    ) -> TripDraft:
        """
        Создаёт проверенный черновик командировки.
        """

        normalized_start_date = self._to_date(
            start_date
        )
        normalized_end_date = self._to_date(
            end_date
        )

        if normalized_end_date < normalized_start_date:
            raise InvalidTripDatesError(
                "Дата окончания командировки не может "
                "быть раньше даты начала."
            )

        return TripDraft(
            city=city,
            start_date=normalized_start_date,
            end_date=normalized_end_date,
        )

    @staticmethod
    def format_trip_summary(
        trip: TripDraft,
    ) -> str:
        """
        Формирует краткую сводку командировки.
        """

        if (
            trip.start_date is None
            or trip.end_date is None
        ):
            raise InvalidTripDatesError(
                "Для формирования сводки необходимо "
                "указать обе даты командировки."
            )

        # Регион может отсутствовать в ответе Nominatim.
        region_line = (
            f"🗺 Регион: {trip.city.region}\n"
            if trip.city.region
            else ""
        )

        # Страна также может отсутствовать
        # у повреждённого или неполного результата.
        country_line = (
            f"🌍 Страна: {trip.city.country}\n"
            if trip.city.country
            else ""
        )

        return (
            "Проверьте данные командировки:\n\n"
            f"📍 Город: {trip.city.name}\n"
            f"{region_line}"
            f"{country_line}"
            f"📅 Начало: "
            f"{trip.start_date.strftime('%d.%m.%Y')}\n"
            f"📅 Окончание: "
            f"{trip.end_date.strftime('%d.%m.%Y')}\n"
            f"📌 Координаты: "
            f"{trip.city.latitude:.5f}, "
            f"{trip.city.longitude:.5f}"
        )