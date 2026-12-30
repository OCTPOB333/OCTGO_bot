"""Тексты сообщений бота и форматирование списков аниме."""

from __future__ import annotations

import html
from typing import TYPE_CHECKING

from animego.config import Settings
from animego.models import Anime

if TYPE_CHECKING:
    from animego.updater import UpdateResult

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
    "/notifications — уведомления о ежедневном обновлении\n"
    "/subscribe — включить уведомления\n"
    "/unsubscribe — выключить уведомления\n"
    "/myid — показать твой Telegram ID\n"
    "/help — эта справка\n\n"
    "Раз в день бот сам обновляет таблицу. Уведомления об этом по умолчанию "
    "<b>выключены</b> — каждый включает их для себя сам через /subscribe или кнопку "
    "«🔔 Уведомления».\n\n"
    "В список и таблицу попадают только аниме с уже вышедшими сериями — "
    "запланированные серии не учитываются.\n"
    "Повторный запуск не создаёт дубликатов: новые аниме дописываются в конец таблицы."
)

# Отказ в доступе (белый список / лимит пользователей). ID показываем, чтобы
# человек мог передать его владельцу и попросить доступ.
ACCESS_DENIED_TEXT = (
    "⛔ Доступ к боту ограничен.\n\n"
    "Твой Telegram ID: <code>{user_id}</code>\n"
    "Если хочешь пользоваться ботом — передай этот ID владельцу."
)

SUBSCRIBERS_LIMIT_TEXT = (
    "⛔ Достигнут лимит подписчиков на уведомления ({limit} чел.).\n"
    "Новые подписки сейчас закрыты — попробуй позже."
)


def access_denied_text(user_id: int) -> str:
    """Сообщение тому, кому бот не разрешает пользоваться."""
    return ACCESS_DENIED_TEXT.format(user_id=user_id)


def subscribers_limit_text(limit: int) -> str:
    """Сообщение, когда достигнут MAX_SUBSCRIBERS."""
    return SUBSCRIBERS_LIMIT_TEXT.format(limit=limit)


def cooldown_text(seconds: int) -> str:
    """Сообщение, когда пользователь запускает /anime или /excel слишком часто."""
    return (
        "⏳ Слишком часто: /anime и /excel нельзя запускать подряд.\n"
        f"Попробуй снова через <b>{seconds} сек.</b>"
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
        "• <b>📊 Скачать Excel</b> — таблица с обложками, сериями и ссылками\n"
        "• <b>🔔 Уведомления</b> — сообщение, когда бот сам обновит таблицу "
        "(по умолчанию выключены)\n\n"
        "Команды: /anime, /excel, /notifications, /help"
    )


def _schedule_description(settings: Settings) -> str:
    """«23:30 (Europe/Moscow)» — во сколько и по какому времени идёт автообновление."""
    return (
        f"{settings.daily_update_time.strftime('%H:%M')} "
        f"({html.escape(settings.timezone)})"
    )


def notifications_text(subscribed: bool, settings: Settings) -> str:
    """Статус подписки на ежедневные уведомления + подсказка, что делать."""
    schedule = _schedule_description(settings)
    warning = ""
    if not settings.daily_update_enabled:
        warning = (
            "\n\n⚠️ Автообновление по расписанию сейчас выключено в настройках сервера — "
            "сообщения начнут приходить, когда его включат."
        )

    if subscribed:
        return (
            "🔔 <b>Уведомления включены</b>\n\n"
            "После каждого ежедневного обновления таблицы "
            f"(обычно в {schedule}) бот пришлёт сюда сообщение: что список обновлён "
            "и какие новые аниме в него добавились. Если новых нет — тоже напишет."
            f"{warning}\n\n"
            "Выключить: кнопка ниже или команда /unsubscribe."
        )

    return (
        "🔕 <b>Уведомления выключены</b>\n\n"
        "Ты не получаешь ежедневных сообщений об обновлении таблицы — это поведение "
        "по умолчанию, каждый решает сам.\n\n"
        "Если включить, бот раз в день в "
        f"{schedule} будет присылать сообщение, что обновил список, "
        "и какие новые аниме добавились."
        f"{warning}\n\n"
        "Включить: кнопка ниже или команда /subscribe."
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


def _chunk_entries(
    header: str, continuation_header: str, entries: list[str], max_length: int
) -> list[str]:
    """Склеивает записи в сообщения, не превышающие лимит Telegram."""
    chunks: list[str] = []
    current = header
    is_first = True
    for entry in entries:
        if not is_first and len(current) + len(entry) > max_length:
            chunks.append(current.rstrip())
            current = continuation_header
        current += entry
        is_first = False
    chunks.append(current.rstrip())
    return chunks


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
    entries = [
        _format_anime_entry(number, anime)
        for number, anime in enumerate(anime_list, start=1)
    ]
    return _chunk_entries(header, continuation_header, entries, max_length)


def format_daily_update(
    result: "UpdateResult", dubbing_slug: str, max_length: int = 4000
) -> list[str]:
    """
    Сообщение(я) подписчикам после ежедневного обновления таблицы:
    что таблица обновлена и какие новые аниме в неё добавились.
    """
    title = html.escape(dubbing_title(dubbing_slug))

    if not result.anime_list:
        return [
            "🔄 <b>Ежедневное обновление таблицы</b>\n\n"
            f"😔 Онгоинги с озвучкой {title} сейчас не найдены — таблица не изменилась."
        ]

    if not result.new_anime:
        return [
            "🔄 <b>Ежедневное обновление таблицы</b>\n\n"
            f"Новых аниме нет — в таблице по-прежнему {len(result.anime_list)} шт. "
            f"(озвучка {title})."
        ]

    if result.created:
        summary = f"Таблица создана: {len(result.anime_list)} аниме с озвучкой {title}."
    else:
        summary = (
            f"Таблица обновлена: добавлено новых — {len(result.new_anime)}, "
            f"всего в таблице — {len(result.anime_list)} (озвучка {title})."
        )

    header = f"🔄 <b>Ежедневное обновление таблицы</b>\n\n{summary}\n\n"
    continuation_header = "🔄 <b>Ежедневное обновление таблицы</b> (продолжение)\n\n"
    entries = [
        _format_anime_entry(number, anime)
        for number, anime in enumerate(result.new_anime, start=1)
    ]
    return _chunk_entries(header, continuation_header, entries, max_length)
