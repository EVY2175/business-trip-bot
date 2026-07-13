""""
Пакет обработчиков Telegram-бота.
"""

from app.handlers.info import router as info_router
from app.handlers.start import router as start_router
from app.handlers.trip import router as trip_router

__all__ = [
    "start_router",
    "trip_router",
    "info_router",
]