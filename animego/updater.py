"""Общая логика обновления: спарсить онгоинги и дописать их в Excel.

Используется и командой /excel в боте, и ежедневным планировщиком.
"""

from __future__ import annotations

from dataclasses import dataclass

from animego import excel, parser
from animego.config import Settings
from animego.models import Anime


@dataclass
class UpdateResult:
    """Что получилось после обновления таблицы."""

    anime_list: list[Anime]  # все найденные подходящие аниме
    new_anime: list[Anime]   # те, которых до этого в таблице не было
    added: int               # сколько строк реально добавлено в Excel
    skipped: int             # сколько уже было в таблице
    created: bool            # была ли таблица создана с нуля


def collect_anime(settings: Settings) -> list[Anime]:
    """Парсит animego.me: онгоинги с нужной озвучкой и вышедшими сериями."""
    session = parser.make_session()
    return parser.find_anime(
        session,
        dubbings=(settings.default_dubbing,),
        statuses=settings.statuses,
    )


def update_table(settings: Settings) -> UpdateResult:
    """
    Парсит онгоинги и дописывает новые в Excel (без дубликатов).

    Возвращает UpdateResult: полный список, список новых аниме и счётчики.
    """
    known_urls = excel.existing_urls(settings.excel_path)
    anime_list = collect_anime(settings)
    new_anime = [
        anime for anime in anime_list if excel.normalize_url(anime.url) not in known_urls
    ]

    session = parser.make_session()
    added, skipped, created = excel.save_to_excel(
        session, anime_list, settings.excel_path, timezone_name=settings.timezone
    )

    return UpdateResult(
        anime_list=anime_list,
        new_anime=new_anime,
        added=added,
        skipped=skipped,
        created=created,
    )
