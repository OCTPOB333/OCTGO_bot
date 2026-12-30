"""Сборка и запуск Telegram-бота (aiogram 3, long polling).

Структура:
    app.py            — создание Bot/Dispatcher, команды меню, запуск
    keyboards.py      — клавиатуры
    texts.py          — тексты и форматирование сообщений
    handlers/         — роутеры по разделам (common, anime, ...)
"""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, ErrorEvent

from animego.bot import texts
from animego.bot.handlers import get_root_router
from animego.config import ConfigError, Settings, load_settings

logger = logging.getLogger(__name__)


def bot_commands(settings: Settings) -> list[BotCommand]:
    """Меню команд Telegram (кнопка «Menu» в чате с ботом)."""
    dubbing_name = texts.dubbing_title(settings.default_dubbing)
    return [
        BotCommand(command="start", description="Запустить бота"),
        BotCommand(command="anime", description=f"Онгоинги с озвучкой {dubbing_name}"),
        BotCommand(command="excel", description="Скачать Excel-таблицу"),
        BotCommand(command="help", description="Справка"),
    ]


def create_bot(settings: Settings) -> Bot:
    return Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_dispatcher(settings: Settings) -> Dispatcher:
    # settings кладём в workflow_data: обработчики получают его просто как аргумент.
    dispatcher = Dispatcher(settings=settings)
    dispatcher.include_router(get_root_router())
    return dispatcher


async def _on_error(event: ErrorEvent) -> bool:
    """Логируем любые необработанные ошибки, чтобы бот не «падал» молча."""
    logger.error("Необработанная ошибка при обработке обновления", exc_info=event.exception)
    return True


async def main() -> None:
    settings = load_settings()
    bot = create_bot(settings)
    dispatcher = create_dispatcher(settings)
    dispatcher.errors.register(_on_error)

    await bot.set_my_commands(bot_commands(settings))
    logger.info("Бот запущен. Озвучка по умолчанию: %s", settings.default_dubbing)

    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()


def run() -> None:
    """Точка входа: настройка логирования и запуск бота."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        asyncio.run(main())
    except ConfigError as error:
        raise SystemExit(f"Ошибка конфигурации: {error}") from error
    except KeyboardInterrupt:
        logger.info("Бот остановлен")
