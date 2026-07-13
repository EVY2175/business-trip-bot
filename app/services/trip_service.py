"""
=========================================================
Сервис управления командировками

Назначение:
Модуль содержит бизнес-логику подготовки командировки.

Сервис не зависит от Telegram и может использоваться
в Telegram-боте, веб-приложении, REST API или тестах.

Проект:
Business Trip Guide
=========================================================
"""

from dataclasses import dataclass
from datetime import datetime

from app.services.geocoder import (
    CityLocation,
    GeocoderError,
    NominatimGeocoder,
)


@dataclass(slots=True, frozen=True)
class TripDraft:
    """
    Черновик командировки.

    Содержит проверенные сведения о городе
    и выбранный пользователем период поездки.

    Атрибуты:
        city:
            Краткое название города.

        city_display_name:
            Полное название города, региона и страны.

        latitude:
            Географическая широта города.

        longitude:
            Географическая долгота города.

        start_date:
            Дата начала командировки.

        end_date:
            Дата окончания командировки.

        osm_id:
            Идентификатор города в OpenStreetMap.

        osm_type:
            Тип объекта OpenStreetMap.
    """

    city: str
    city_display_name: str
    latitude: float
    longitude: float
    start_date: datetime
    end_date: datetime
    osm_id: int
    osm_type: str


class TripServiceError(Exception):
    """
    Базовая ошибка сервиса командировок.
    """


class CityNotFoundError(TripServiceError):
    """
    Ошибка, возникающая, если город не найден.
    """


class InvalidTripDatesError(TripServiceError):
    """
    Ошибка некорректного периода командировки.
    """


class TripService:
    """
    Сервис подготовки и проверки данных командировки.

    Отвечает за:
        • поиск города через геокодер;
        • выбор подходящего результата;
        • проверку дат поездки;
        • создание структурированного черновика;
        • подготовку данных для погодного сервиса.

    Telegram-обработчики не должны самостоятельно
    обращаться к Nominatim. Для этого используется
    данный сервис.
    """

    def __init__(
        self,
        geocoder: NominatimGeocoder,
        country_code: str = "ru",
    ) -> None:
        """
        Создаёт экземпляр сервиса командировок.

        Аргументы:
            geocoder:
                Настроенный клиент Nominatim.

            country_code:
                Код страны, в пределах которой
                выполняется поиск городов.
        """

        # Сохраняем геокодер как зависимость сервиса.
        # Такой подход позволяет позднее заменить Nominatim
        # другим источником без изменения Telegram-логики.
        self._geocoder = geocoder

        # Для первого этапа ищем города только в России.
        self._country_code = country_code

    async def find_city(
        self,
        city_name: str,
    ) -> CityLocation:
        """
        Ищет город и возвращает наиболее подходящий вариант.

        Аргументы:
            city_name:
                Название города, введённое пользователем.

        Возвращает:
            CityLocation:
                Проверенные координаты и сведения о городе.

        Исключения:
            ValueError:
                Если название города слишком короткое.

            CityNotFoundError:
                Если город не найден.

            GeocoderError:
                Если возникла ошибка Nominatim.
        """

        # Удаляем лишние пробелы по краям строки.
        normalized_city_name = city_name.strip()

        if len(normalized_city_name) < 2:
            raise ValueError(
                "Название города должно содержать "
                "минимум два символа."
            )

        try:
            # Запрашиваем несколько вариантов,
            # чтобы позднее можно было показать пользователю выбор.
            locations = await self._geocoder.search_city(
                query=normalized_city_name,
                country_code=self._country_code,
                limit=5,
            )

        except GeocoderError:
            # Не скрываем сетевую ошибку геокодера.
            # Обработчик Telegram сможет показать пользователю
            # корректное сообщение о временной недоступности сервиса.
            raise

        if not locations:
            raise CityNotFoundError(
                f"Город «{normalized_city_name}» не найден."
            )

        # На первом этапе используем первый результат Nominatim.
        # Следующим шагом добавим выбор из нескольких вариантов.
        return locations[0]

    def create_trip_draft(
        self,
        city: CityLocation,
        start_date: datetime,
        end_date: datetime,
    ) -> TripDraft:
        """
        Создаёт проверенный черновик командировки.

        Аргументы:
            city:
                Результат геокодирования города.

            start_date:
                Дата начала командировки.

            end_date:
                Дата окончания командировки.

        Возвращает:
            TripDraft:
                Подготовленный объект командировки.

        Исключения:
            InvalidTripDatesError:
                Если дата окончания раньше даты начала.
        """

        # Проверяем правильный порядок дат.
        if end_date < start_date:
            raise InvalidTripDatesError(
                "Дата окончания командировки не может "
                "быть раньше даты начала."
            )

        # Создаём неизменяемый объект черновика поездки.
        return TripDraft(
            city=city.name,
            city_display_name=city.display_name,
            latitude=city.latitude,
            longitude=city.longitude,
            start_date=start_date,
            end_date=end_date,
            osm_id=city.osm_id,
            osm_type=city.osm_type,
        )

    @staticmethod
    def format_trip_summary(
        trip: TripDraft,
    ) -> str:
        """
        Формирует краткое описание командировки.

        Аргументы:
            trip:
                Подготовленный черновик поездки.

        Возвращает:
            str:
                Текст для показа пользователю.
        """

        # Форматирование находится в сервисе временно.
        # Позднее перенесём шаблоны сообщений
        # в отдельный модуль форматирования.
        return (
            "Проверьте данные командировки:\n\n"
            f"📍 Город: {trip.city}\n"
            f"🗺 Регион: {trip.city_display_name}\n"
            f"📅 Начало: {trip.start_date.strftime('%d.%m.%Y')}\n"
            f"📅 Окончание: {trip.end_date.strftime('%d.%m.%Y')}\n"
            f"📌 Координаты: "
            f"{trip.latitude:.5f}, {trip.longitude:.5f}"
        )