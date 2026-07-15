"""
=========================================================
Сервис поиска населённых пунктов

Назначение:
Модуль содержит бизнес-логику международного поиска
городов и других населённых пунктов.

Сервис:
• разбирает пользовательский запрос;
• определяет указанную страну;
• использует альтернативные названия города;
• выполняет поиск через геокодер;
• удаляет дубли;
• оценивает качество совпадений;
• определяет неоднозначные результаты.

Сервис не зависит от Telegram.

Проект:
Business Trip Guide
=========================================================
"""

import re
import unicodedata

from rapidfuzz import fuzz

from app.models.location import CityLocation
from app.services.geocoder import NominatimGeocoder
from app.utils.location_query import parse_location_query


class CitySearchServiceError(Exception):
    """
    Базовая ошибка сервиса поиска городов.
    """


class CityNotFoundError(CitySearchServiceError):
    """
    Ошибка, возникающая, если подходящий город не найден.
    """


class CityAmbiguousError(CitySearchServiceError):
    """
    Ошибка, возникающая, если найдено несколько
    равнозначных населённых пунктов.

    Список вариантов можно показать пользователю
    в виде inline-кнопок Telegram.
    """

    def __init__(
        self,
        query: str,
        candidates: list[CityLocation],
    ) -> None:
        """
        Создаёт ошибку неоднозначного результата.

        Аргументы:
            query:
                Исходный запрос пользователя.

            candidates:
                Список подходящих населённых пунктов.
        """

        # Сохраняем исходный запрос.
        self.query = query

        # Сохраняем варианты для последующего выбора.
        self.candidates = candidates

        super().__init__(
            f"Для запроса «{query}» найдено "
            f"несколько населённых пунктов."
        )


class CitySearchService:
    """
    Сервис международного поиска населённых пунктов.

    Отвечает за:
        • разбор города и страны;
        • поиск по альтернативным названиям;
        • нечёткое сравнение;
        • удаление дублей;
        • ранжирование результатов;
        • автоматический выбор однозначного результата;
        • возврат вариантов при неоднозначности.

    HTTP-запросы выполняет NominatimClient
    через сервис NominatimGeocoder.
    """

    # Минимально допустимая оценка совпадения.
    #
    # Значение 82 допускает небольшие опечатки,
    # но отбрасывает заметно отличающиеся названия.
    _MIN_MATCH_SCORE = 82.0

    # Минимальная разница между первым и вторым результатом,
    # при которой первый результат считается однозначным.
    _MIN_SCORE_GAP = 8.0

    # Максимальное количество вариантов,
    # предлагаемых пользователю.
    _MAX_CANDIDATES = 5

    def __init__(
        self,
        geocoder: NominatimGeocoder,
    ) -> None:
        """
        Создаёт сервис поиска городов.

        Аргументы:
            geocoder:
                Настроенный сервис геокодирования.
        """

        # Сохраняем геокодер как зависимость.
        self._geocoder = geocoder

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
            • удаление повторяющихся пробелов.

        Примеры:
            Санкт-Петербург → санкт петербург
            Ростов-на-Дону → ростов на дону
            САНКТ  ПЕТЕРБУРГ → санкт петербург
        """

        # Приводим строку к единой Unicode-форме.
        normalized = unicodedata.normalize(
            "NFKC",
            name,
        )

        # Убираем различия регистра и буквы «ё».
        normalized = normalized.casefold().replace(
            "ё",
            "е",
        )

        # Разные варианты дефиса и тире заменяем пробелами.
        normalized = re.sub(
            r"[-‐-‒–—―]+",
            " ",
            normalized,
        )

        # Оставляем только буквы, цифры и пробелы.
        normalized = re.sub(
            r"[^\w\s]",
            " ",
            normalized,
            flags=re.UNICODE,
        )

        # Несколько пробелов заменяем одним.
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
        Рассчитывает качество совпадения результата.

        Аргументы:
            query:
                Один из вариантов названия города.

            location:
                Населённый пункт, найденный геокодером.

        Возвращает:
            Оценку соответствия от 0 до 100.
        """

        normalized_query = cls._normalize_name(query)
        normalized_name = cls._normalize_name(
            location.name
        )
        normalized_display_name = cls._normalize_name(
            location.display_name
        )

        # Полное совпадение краткого названия
        # является наиболее надёжным результатом.
        if normalized_query == normalized_name:
            return 100.0

        # Сравниваем краткое название с учётом опечаток.
        name_score = float(
            fuzz.WRatio(
                normalized_query,
                normalized_name,
            )
        )

        # Полное название с регионом и страной
        # используется как дополнительный сигнал.
        display_score = float(
            fuzz.partial_ratio(
                normalized_query,
                normalized_display_name,
            )
        )

        # Полное адресное название имеет меньший вес,
        # поскольку в нём содержится много дополнительных слов.
        return max(
            name_score,
            display_score * 0.9,
        )

    @staticmethod
    def _remove_duplicates(
        locations: list[CityLocation],
    ) -> list[CityLocation]:
        """
        Удаляет повторяющиеся результаты OpenStreetMap.

        Уникальность определяется по сочетанию:
            • osm_type;
            • osm_id.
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
        query: str,
        country_code: str | None = None,
        limit: int = 10,
    ) -> list[CityLocation]:
        """
        Ищет и ранжирует населённые пункты.

        Поддерживаемые примеры:
            Москва
            Москва Россия
            Москва, Россия
            Санкт-Петербург США
            Санкт-Петербург, США
            Saint Petersburg USA
            Paris France
            London UK

        Аргументы:
            query:
                Полный пользовательский запрос.

            country_code:
                Необязательный ISO-код страны.
                Имеет приоритет над страной,
                указанной в пользовательском запросе.

            limit:
                Максимальное количество результатов
                одного запроса к Nominatim.

        Возвращает:
            Список подходящих населённых пунктов,
            отсортированный по релевантности.
        """

        # Разбираем запрос на название города,
        # страну и альтернативные варианты названия.
        location_query = parse_location_query(query)

        # Отдельно переданный код страны
        # имеет приоритет над кодом из строки.
        effective_country_code = (
            country_code
            or location_query.country_code
        )

        city_name = location_query.city_name.strip()

        if len(city_name) < 2:
            raise ValueError(
                "Название города должно содержать "
                "минимум два символа."
            )

        # Используем все подготовленные варианты названия.
        search_names = (
            location_query.search_names
            or (city_name,)
        )

        all_locations: list[CityLocation] = []

        # Выполняем отдельный запрос для каждого
        # варианта международного названия.
        for search_name in search_names:
            locations = await self._geocoder.search_city(
                query=search_name,
                country_code=effective_country_code,
                limit=limit,
            )

            all_locations.extend(locations)

        # Удаляем повторяющиеся объекты OpenStreetMap.
        unique_locations = self._remove_duplicates(
            all_locations
        )

        scored_locations: list[
            tuple[float, CityLocation]
        ] = []

        for location in unique_locations:
            # Оцениваем найденный объект по каждому
            # варианту названия города.
            scores = [
                self._calculate_match_score(
                    query=search_name,
                    location=location,
                )
                for search_name in search_names
            ]

            best_score = max(scores)

            # Исключаем результаты со слабым совпадением.
            if best_score < self._MIN_MATCH_SCORE:
                continue

            scored_locations.append(
                (best_score, location)
            )

        # Размещаем наиболее подходящие результаты первыми.
        scored_locations.sort(
            key=lambda item: item[0],
            reverse=True,
        )

        return [
            location
            for _, location in scored_locations[
                :self._MAX_CANDIDATES
            ]
        ]

    async def find_city(
        self,
        query: str,
        country_code: str | None = None,
    ) -> CityLocation:
        """
        Возвращает один однозначно подходящий город.

        Если найдено несколько близких вариантов,
        выбрасывает CityAmbiguousError.

        Аргументы:
            query:
                Полный запрос пользователя.

            country_code:
                Необязательное ограничение по стране.

        Возвращает:
            Однозначно выбранный CityLocation.

        Исключения:
            CityNotFoundError:
                Если подходящих результатов нет.

            CityAmbiguousError:
                Если пользователь должен выбрать
                один вариант из нескольких.
        """

        location_query = parse_location_query(query)

        candidates = await self.search_cities(
            query=query,
            country_code=country_code,
        )

        if not candidates:
            raise CityNotFoundError(
                f"Город «{query.strip()}» не найден."
            )

        # Единственный найденный результат
        # можно выбрать автоматически.
        if len(candidates) == 1:
            return candidates[0]

        search_names = (
            location_query.search_names
            or (location_query.city_name,)
        )

        # Рассчитываем максимальную оценку
        # первого результата.
        first_score = max(
            self._calculate_match_score(
                query=search_name,
                location=candidates[0],
            )
            for search_name in search_names
        )

        # Рассчитываем максимальную оценку
        # второго результата.
        second_score = max(
            self._calculate_match_score(
                query=search_name,
                location=candidates[1],
            )
            for search_name in search_names
        )

        # Если первый вариант значительно лучше второго,
        # выбираем его без дополнительного вопроса.
        if (
            first_score > second_score
            and first_score - second_score
            >= self._MIN_SCORE_GAP
        ):
            return candidates[0]

        # Несколько близких результатов
        # должен разрешить пользователь.
        raise CityAmbiguousError(
            query=query.strip(),
            candidates=candidates,
        )
