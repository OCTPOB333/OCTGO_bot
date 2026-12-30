"""Тексты сообщений бота и форматирование списка аниме."""

from __future__ import annotations

import html

from animego.models import Anime

# Человекочитаемые названия озвучек (слаг из URL -> название на сайте)
DUBBING_TITLES = {
    "aniliberty": "AniLiberty",
    "anilibria": "AniLibria",
    "anidub": "AniDUB",
    "animevost": "AnimeVost",
    "anistar": "AniStar",
    "subtitles": "Субтитры",
}

STATUS_SEARCH = (
    "⏳ Ищу онгоинги с озвучкой {dubbing} на animego.me…\n"
    "Это занимает ~15–20 секунд."
)
STATUS_EXCEL = (
    "⏳ Собираю данные и обновляю Excel-таблицу…\n"
    "Это занимает ~15–20 секунд."
)
ERROR_TEXT = "❌ Не удалось получить данные с animego.me. Попробуй ещё раз чуть позже."

HELP_TEXT = (
    "ℹ️ <b>Справка</b>\n\n"
    "/anime — найти онгоинги с озвучкой и показать список\n"
    "/excel — обновить Excel-таблицу и прислать её файлом\n"
    "/help — эта справка\n\n"
    "В список и таблицу попадают только аниме с уже вышедшими сериями — "
    "запланированные серии не учитываются.\n"
    "Повторный запуск не создаёт дубликатов: новые аниме дописываются в конец таблицы."
)


def dubbing_title(slug: str) -> str:
    """Слаг озвучки -> красивое название («aniliberty» -> «AniLiberty»)."""
    return DUBBING_TITLES.get(slug, slug)


def start_text(dubbing_slug: str) -> str:
    title = html.escape(dubbing_title(dubbing_slug))
    return (
        "👋 Привет! Я бот-парсер animego.me.\n\n"
        f"Слежу за онгоингами с озвучкой <b>{title}</b> и показываю только "
        "уже вышедшие серии — без запланированных.\n\n"
        "Что умею:\n"
        "• <b>🎬 Онгоинги</b> — список с номером вышедшей серии, датой и ссылкой\n"
        "• <b>📊 Скачать Excel</b> — таблица с обложками, сериями и ссылками\n\n"
        "Команды: /anime, /excel, /help"
    )


def _format_anime_entry(number: int, anime: Anime) -> str:
    """Одно аниме в HTML-разметке Telegram."""
    url = html.escape(anime.url, quote=True)
    title = html.escape(anime.title)
    first_line = f'{number}. <a href="{url}"><b>{title}</b></a>'
    if anime.original_title:
        first_line += f" <i>/ {html.escape(anime.original_title)}</i>"

    lines = [first_line]
    episode = anime.released_episode
    if episode is not None:
        episode_line = f"    📺 {episode.number}-я серия — {episode.date.strftime('%d.%m.%Y')}"
        if anime.episodes_total:
            episode_line += f" (из {anime.episodes_total})"
        lines.append(episode_line)

    return "\n".join(lines) + "\n\n"


def format_anime_list(anime_list: list[Anime], dubbing_slug: str, max_length: int = 4000) -> list[str]:
    """
    Форматирует список аниме в одно или несколько сообщений (лимит Telegram — 4096 символов).
    Возвращает список готовых HTML-строк.
    """
    title = html.escape(dubbing_title(dubbing_slug))
    if not anime_list:
        return [f"😔 Онгоинги с озвучкой «{title}» сейчас не найдены."]

    header = f"🎬 <b>Онгоинги с озвучкой {title}</b> — {len(anime_list)} шт.\n\n"
    continuation_header = f"🎬 <b>Онгоинги с озвучкой {title}</b> (продолжение)\n\n"

    chunks: list[str] = []
    current = header
    for number, anime in enumerate(anime_list, start=1):
        entry = _format_anime_entry(number, anime)
        if current != header and len(current) + len(entry) > max_length:
            chunks.append(current.rstrip())
            current = continuation_header
        current += entry
    chunks.append(current.rstrip())
    return chunks
