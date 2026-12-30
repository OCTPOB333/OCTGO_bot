"""Сборка и запуск Telegram-бота (aiogram 3, long polling).

Структура:
    app.py            — создание Bot/Dispatcher, команды меню, запуск
    scheduler.py      — ежедневное обновление таблицы и уведомления подписчиков
    keyboards.py      — клавиатуры
    texts.py          — тексты и форматирование сообщений
    handlers/         — роутеры по разделам (common, anime, notifications)
"""

from __future__ import annotations

import asyncio
import contextlib
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, ErrorEvent

from animego.access import AccessControl
from animego.bot import texts
from animego.bot.handlers import get_root_router
from animego.bot.middlewares import AccessMiddleware
from animego.bot.scheduler import scheduler_loop
from animego.config import ConfigError, Settings, load_settings
from animego.subscribers import SubscriberStore

logger = logging.getLogger(__name__)


def bot_commands(settings: Settings) -> list[BotCommand]:
    """Меню команд Telegram (кнопка «Menu» в чате с ботом)."""
    dubbing_name = texts.dubbing_title(settings.default_dubbing)
    return [
        BotCommand(command="start", description="Запустить бота"),
        BotCommand(command="anime", description=f"Онгоинги с озвучкой {dubbing_name}"),
        BotCommand(command="excel", description="Скачать Excel-таблицу"),
        BotCommand(command="notifications", description="Уведомления об обновлении"),
        BotCommand(command="myid", description="Показать мой Telegram ID"),
        BotCommand(command="help", description="Справка"),
    ]


def create_bot(settings: Settings) -> Bot:
    return Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_access_control(settings: Settings) -> AccessControl:
    """Контроль доступа: белый список, лимит пользователей и пауза команд."""
    return AccessControl(
        settings.subscribers_db,
        allowed_user_ids=settings.allowed_user_ids,
        max_users=settings.max_users,
        cooldown_seconds=settings.command_cooldown_seconds,
    )


def create_dispatcher(
    settings: Settings,
    subscribers: SubscriberStore | None = None,
    access: AccessControl | None = None,
) -> Dispatcher:
    # settings, subscribers и access кладём в workflow_data: обработчики
    # получают их просто как аргументы по имени.
    if subscribers is None:
        subscribers = SubscriberStore(settings.subscribers_db)
    if access is None:
        access = create_access_control(settings)
    dispatcher = Dispatcher(settings=settings, subscribers=subscribers, access=access)

    # Проверка доступа стоит перед всеми обработчиками сообщений и кнопок.
    access_middleware = AccessMiddleware()
    dispatcher.message.outer_middleware(access_middleware)
    dispatcher.callback_query.outer_middleware(access_middleware)

    dispatcher.include_router(get_root_router())
    return dispatcher


def _access_description(settings: Settings) -> str:
    """Короткое описание режима доступа для лога при старте."""
    if settings.allowed_user_ids:
        ids = ", ".join(str(user_id) for user_id in sorted(settings.allowed_user_ids))
        return f"белый список ({len(settings.allowed_user_ids)} ID: {ids})"
    if settings.max_users > 0:
        return f"публичный, лимит пользователей MAX_USERS={settings.max_users}"
    return "публичный, без ограничения пользователей"


async def _on_error(event: ErrorEvent) -> bool:
    """Логируем любые необработанные ошибки, чтобы бот не «падал» молча."""
    logger.error("Необработанная ошибка при обработке обновления", exc_info=event.exception)
    return True


async def main() -> None:
    settings = load_settings()
    bot = create_bot(settings)
    subscribers = SubscriberStore(settings.subscribers_db)
    access = create_access_control(settings)
    dispatcher = create_dispatcher(settings, subscribers, access)
    dispatcher.errors.register(_on_error)

    await bot.set_my_commands(bot_commands(settings))
    logger.info(
        "Бот запущен. Озвучка: %s. Ежедневное обновление: %s. Доступ: %s. "
        "Пауза команд: %s сек. Лимит подписчиков: %s.",
        settings.default_dubbing,
        (
            f"включено, каждый день в {settings.daily_update_time.strftime('%H:%M')} "
            f"({settings.timezone})"
            if settings.daily_update_enabled
            else "выключено (DAILY_UPDATE_ENABLED=false)"
        ),
        _access_description(settings),
        settings.command_cooldown_seconds,
        settings.max_subscribers or "без лимита",
    )

    scheduler_task: asyncio.Task | None = None
    if settings.daily_update_enabled:
        scheduler_task = asyncio.create_task(
            scheduler_loop(bot, settings, subscribers), name="daily-update"
        )

    try:
        await dispatcher.start_polling(bot)
    finally:
        if scheduler_task is not None:
            scheduler_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await scheduler_task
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
