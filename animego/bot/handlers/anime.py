"""Команды работы с аниме: /anime (список онгоингов) и /excel (таблица)."""

from __future__ import annotations

import asyncio
import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import FSInputFile, LinkPreviewOptions, Message

from animego import updater
from animego.bot import keyboards, texts
from animego.config import Settings

router = Router(name="anime")
logger = logging.getLogger(__name__)

NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


@router.message(Command("anime"))
@router.message(F.text == keyboards.BTN_ANIME)
async def cmd_anime(message: Message, settings: Settings) -> None:
    """Показывает онгоинги с озвучкой из настроек (только вышедшие серии)."""
    dubbing_name = texts.dubbing_title(settings.default_dubbing)
    status_message = await message.answer(texts.STATUS_SEARCH.format(dubbing=dubbing_name))

    try:
        # Синхронный парсинг — в отдельном потоке, чтобы не блокировать event loop бота.
        anime_list = await asyncio.to_thread(updater.collect_anime, settings)
    except Exception:
        logger.exception("Не удалось получить список аниме с animego.me")
        await status_message.edit_text(texts.ERROR_TEXT)
        return

    chunks = texts.format_anime_list(anime_list, settings.default_dubbing)
    # Первым куском заменяем сообщение-статус, остальные (если есть) шлём следом.
    await status_message.edit_text(chunks[0], link_preview_options=NO_PREVIEW)
    for chunk in chunks[1:]:
        await message.answer(chunk, link_preview_options=NO_PREVIEW)


@router.message(Command("excel"))
@router.message(F.text == keyboards.BTN_EXCEL)
async def cmd_excel(message: Message, settings: Settings) -> None:
    """Обновляет общую Excel-таблицу (без дубликатов) и присылает её файлом."""
    status_message = await message.answer(texts.STATUS_EXCEL)

    try:
        result = await asyncio.to_thread(updater.update_table, settings)
    except Exception:
        logger.exception("Не удалось обновить Excel-таблицу")
        await status_message.edit_text(texts.ERROR_TEXT)
        return

    if result.created:
        caption = f"📊 Создана новая таблица: {len(result.anime_list)} аниме."
    elif result.added:
        caption = (
            f"📊 Таблица обновлена: добавлено {result.added}, "
            f"уже было в таблице {result.skipped}."
        )
    else:
        caption = f"📊 Новых аниме нет: все {result.skipped} уже в таблице."

    await status_message.delete()
    await message.answer_document(FSInputFile(settings.excel_path), caption=caption)
