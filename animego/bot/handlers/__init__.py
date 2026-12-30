"""Обработчики команд бота, сгруппированные по разделам (роутеры aiogram)."""

from aiogram import Router

from animego.bot.handlers.anime import router as anime_router
from animego.bot.handlers.common import router as common_router
from animego.bot.handlers.notifications import router as notifications_router


def get_root_router() -> Router:
    """Собирает все роутеры в один. Новые разделы бота подключаются здесь."""
    root_router = Router(name="root")
    root_router.include_router(common_router)
    root_router.include_router(anime_router)
    root_router.include_router(notifications_router)
    return root_router
