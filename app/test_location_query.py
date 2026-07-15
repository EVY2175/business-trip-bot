"""
Проверка парсера населённого пункта.
"""

from app.utils.location_query import (
    parse_location_query,
)

tests = [

    "Москва",

    "Москва Россия",

    "Москва, Россия",

    "Saint Petersburg USA",

    "Санкт-Петербург США",

    "Париж Франция",

    "London UK",
]

for test in tests:

    result = parse_location_query(test)

    print("=" * 50)

    print(test)

    print(result)
    