"""Команды работы с аниме: /anime (список онгоингов) и /excel (таблица)."""

from __future__ import annotations

import asyncio
import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import FSInputFile, LinkPreviewOptions, Message

from animego import excel, parser
from animego.bot import keyboards, texts
from animego.config import Settings
from animego.models import Anime

router = Router(name="anime")
logger = logging.getLogger(__name__)

NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


# Синхронные функции ниже выполняются в отдельном потоке (asyncio.to_thread),
# чтобы не блокировать event loop бота, пока идут запросы к animego.me.

def _collect_anime(settings: Settings) -> list[Anime]:
    session = parser.make_session()
    return parser.find_anime(
        session,
        dubbings=(settings.default_dubbing,),
        statuses=settings.statuses,
    )


def _export_to_excel(settings: Settings, anime_list: list[Anime]) -> tuple[int, int, bool]:
    session = parser.make_session()
    return excel.save_to_excel(session, anime_list, settings.excel_path)


@router.message(Command("anime"))
@router.message(F.text == keyboards.BTN_ANIME)
async def cmd_anime(message: Message, settings: Settings) -> None:
    """Показывает онгоинги с озвучкой из настроек (только вышедшие серии)."""
    dubbing_name = texts.dubbing_title(settings.default_dubbing)
    status_message = await message.answer(texts.STATUS_SEARCH.format(dubbing=dubbing_name))

    try:
        anime_list = await asyncio.to_thread(_collect_anime, settings)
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
        anime_list = await asyncio.to_thread(_collect_anime, settings)
        added, skipped, created = await asyncio.to_thread(_export_to_excel, settings, anime_list)
    except Exception:
        logger.exception("Не удалось обновить Excel-таблицу")
        await status_message.edit_text(texts.ERROR_TEXT)
        return

    if created:
        caption = f"📊 Создана новая таблица: {len(anime_list)} аниме."
    elif added:
        caption = f"📊 Таблица обновлена: добавлено {added}, уже было в таблице {skipped}."
    else:
        caption = f"📊 Новых аниме нет: все {skipped} уже в таблице."

    await status_message.delete()
    await message.answer_document(FSInputFile(settings.excel_path), caption=caption)
