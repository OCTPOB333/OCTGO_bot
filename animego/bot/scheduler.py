"""Ежедневное обновление таблицы по расписанию и уведомления подписчиков.

Как работает:
    - планировщик живёт фоновой asyncio-задачей рядом с polling'ом бота;
    - каждый день в DAILY_UPDATE_TIME (по часовому поясу TIMEZONE) он парсит
      онгоинги и дописывает новые в Excel;
    - после обновления сообщение получают только те, кто включил уведомления
      (/subscribe или кнопка «🔔 Уведомления»). По умолчанию подписок нет.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, time as dt_time
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import LinkPreviewOptions

from animego import updater
from animego.bot import texts
from animego.config import Settings
from animego.subscribers import SubscriberStore

logger = logging.getLogger(__name__)

NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def next_run_datetime(now: datetime, target: dt_time) -> datetime:
    """Ближайший момент, когда наступит время target (сегодня или завтра)."""
    candidate = now.replace(
        hour=target.hour, minute=target.minute, second=0, microsecond=0
    )
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate


def seconds_until_next_run(now: datetime, target: dt_time) -> float:
    """Сколько секунд ждать до следующего запуска в target."""
    return (next_run_datetime(now, target) - now).total_seconds()


async def run_scheduled_update(
    bot: Bot, settings: Settings, subscribers: SubscriberStore
) -> updater.UpdateResult | None:
    """
    Один запуск ежедневного обновления: парсинг → Excel → рассылка подписчикам.

    Возвращает результат обновления или None, если парсинг не удался.
    """
    try:
        result = await asyncio.to_thread(updater.update_table, settings)
    except Exception:
        # Ошибку только логируем: подписчикам не шлём, чтобы не пугать их
        # техническими подробностями; в следующий раз попробуем снова.
        logger.exception("Ежедневное обновление таблицы не удалось")
        return None

    logger.info(
        "Ежедневное обновление: добавлено %d, уже было в таблице %d, подписчиков %d",
        result.added,
        result.skipped,
        subscribers.count(),
    )

    recipients = subscribers.subscribers()
    if settings.allowed_user_ids:
        # Если включён белый список, не шлём уведомления тем, кого из него убрали.
        recipients = [
            (user_id, chat_id)
            for user_id, chat_id in recipients
            if user_id in settings.allowed_user_ids
        ]
    if not recipients:
        return result

    chunks = texts.format_daily_update(result, settings.default_dubbing)
    for _, chat_id in recipients:
        try:
            for chunk in chunks:
                await bot.send_message(chat_id, chunk, link_preview_options=NO_PREVIEW)
        except (TelegramForbiddenError, TelegramBadRequest) as error:
            # Пользователь заблокировал бота или удалил чат — убираем подписку,
            # чтобы не пытаться писать ему каждый день.
            logger.warning("Чат %s недоступен (%s) — убираю из подписчиков", chat_id, error)
            subscribers.remove_chat(chat_id)
        except Exception as error:
            logger.warning("Не удалось отправить уведомление в чат %s: %s", chat_id, error)

    return result


async def scheduler_loop(
    bot: Bot, settings: Settings, subscribers: SubscriberStore
) -> None:
    """Бесконечный цикл: спим до ближайшего DAILY_UPDATE_TIME и обновляем таблицу."""
    zone = ZoneInfo(settings.timezone)
    while True:
        now = datetime.now(zone)
        run_at = next_run_datetime(now, settings.daily_update_time)
        delay = (run_at - now).total_seconds()
        logger.info(
            "Следующее ежедневное обновление: %s (%s), через %.0f мин.",
            run_at.strftime("%d.%m.%Y %H:%M"),
            settings.timezone,
            delay / 60,
        )
        await asyncio.sleep(delay)
        await run_scheduled_update(bot, settings, subscribers)
