"""Работа с сайтом animego.me: запросы страниц и разбор HTML (requests + BeautifulSoup)."""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import date
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from animego.models import Anime, AnimeCard, Dubbing, ReleasedEpisode

logger = logging.getLogger(__name__)

BASE_URL = "https://animego.me"

# Представляемся обычным браузером, иначе сайт может не отдать страницу.
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}

TIMEOUT = 20          # сколько секунд ждать ответ сервера
REQUEST_DELAY = 0.4   # пауза между запросами, чтобы не нагружать сайт

# Названия месяцев в датах на сайте: «27 декабря 2026»
MONTHS = {
    "января": 1, "февраля": 2, "марта": 3, "апреля": 4, "мая": 5, "июня": 6,
    "июля": 7, "августа": 8, "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12,
}


# ---------------------------------------------------------------------------
# Загрузка страниц
# ---------------------------------------------------------------------------

def make_session() -> requests.Session:
    """Сессия requests: переиспользует соединение и хранит заголовки."""
    session = requests.Session()
    session.headers.update(HEADERS)
    return session


def get_soup(session: requests.Session, url: str) -> BeautifulSoup | None:
    """Скачивает страницу и возвращает BeautifulSoup. Для 404 возвращает None."""
    response = session.get(url, timeout=TIMEOUT)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


# ---------------------------------------------------------------------------
# Списки аниме (онгоинги и т.п.)
# ---------------------------------------------------------------------------

def collect_anime_cards(
    session: requests.Session, start_path: str, delay: float = REQUEST_DELAY
) -> list[AnimeCard]:
    """
    Собирает карточки аниме со всех страниц списка.

    Пагинация на сайте устроена как кнопка «Загрузить ещё» со ссылкой
    на следующую страницу. Идём по этим ссылкам, пока они есть.
    """
    cards: dict[str, AnimeCard] = {}  # url -> карточка (заодно защищает от дублей)
    next_path: str | None = start_path

    while next_path:
        soup = get_soup(session, urljoin(BASE_URL, next_path))
        if soup is None:
            break

        # .ani-list__item — карточка аниме в списке.
        # :not(.entity-list-skeleton) отсекает карточку-«заглушку» для загрузки.
        for card in soup.select(".ani-list__item:not(.entity-list-skeleton)"):
            title_link = card.select_one(".ani-list__item-title a")
            if not title_link or not title_link.get("href"):
                continue

            url = urljoin(BASE_URL, title_link["href"])
            if url in cards:
                continue

            poster = card.select_one(".ani-list__item-picture img")
            cards[url] = AnimeCard(
                title=title_link.get_text(strip=True),
                url=url,
                poster=poster.get("src") if poster else None,
            )

        # Ищем кнопку «Загрузить ещё» — это и есть ссылка на следующую страницу.
        next_path = None
        for link in soup.select("a[href]"):
            if "Загрузить ещё" in link.get_text():
                next_path = link["href"]
                break

        time.sleep(delay)

    return list(cards.values())


# ---------------------------------------------------------------------------
# Таблица серий (берём только вышедшие)
# ---------------------------------------------------------------------------

def parse_russian_date(text: str) -> date | None:
    """Превращает «27 декабря 2026» в date(2026, 12, 27). Если не вышло — None."""
    match = re.search(r"(\d{1,2})\s+([а-яё]+)\s+(\d{4})", text.lower())
    if not match:
        return None

    day, month_name, year = match.groups()
    month = MONTHS.get(month_name)
    if month is None:
        return None

    try:
        return date(int(year), month, int(day))
    except ValueError:
        return None


def _parse_schedule_cells(cells) -> list[dict]:
    """
    Разбирает ячейки таблицы серий в список серий.

    В вёрстке таблица — это не <table>, а плоский набор div'ов:
        [номер серии] [название] [дата (data-episode)] [статус]
    Номер серии (класс g-col-4) начинает новую строку, дальше идут
    название (g-col-5), дата (элемент с data-episode) и статус.

    Статус:
      - пусто                -> серия уже вышла;
      - «через 6 дней» и т.п. -> серия запланирована (её пропускаем).
    """
    episodes: list[dict] = []
    current: dict | None = None

    for cell in cells:
        classes = cell.get("class", [])

        if "g-col-4" in classes:
            # Начало новой строки — номер серии.
            match = re.search(r"\d+", cell.get_text(" ", strip=True))
            current = {
                "number": int(match.group()) if match else None,
                "title": None,
                "date": None,
                "date_text": None,
                "status": "",
                "released": False,
            }
            episodes.append(current)
            continue

        if current is None:
            continue

        if "g-col-5" in classes:
            current["title"] = cell.get_text(" ", strip=True)
        elif "data-episode" in cell.attrs:
            # Ячейка даты выхода серии.
            current["date_text"] = cell.get_text(" ", strip=True)
            current["date"] = parse_russian_date(current["date_text"])
            if str(cell.get("data-number", "")).isdigit():
                current["number"] = int(cell["data-number"])
        else:
            # Всё, что идёт после даты — статус серии.
            current["status"] = cell.get_text(" ", strip=True)

    today = date.today()
    for episode in episodes:
        # Вышедшая серия: нет подписи статуса и дата не в будущем.
        episode["released"] = (
            not episode["status"]
            and episode["date"] is not None
            and episode["date"] <= today
        )

    return episodes


def parse_schedule(soup: BeautifulSoup) -> list[dict]:
    """Серии, которые уже есть в HTML страницы (первые ~4 строки таблицы)."""
    content = soup.select_one(".schedule-episodes-table [data-schedule-episodes-content]")
    if content is None:
        return []
    return _parse_schedule_cells(content.find_all(recursive=False))


def load_more_schedule(
    session: requests.Session, soup: BeautifulSoup, referer: str, delay: float = REQUEST_DELAY
) -> list[dict]:
    """
    Догружает следующие страницы таблицы серий (бесконечная прокрутка).

    Нужна редко: только если среди первых строк оказались одни запланированные
    серии, а вышедшие ещё не попали в видимую часть таблицы.
    Сайт отдаёт продолжение как JSON: {"data": {"content": "<html>", "endPage": bool}}.
    """
    table = soup.select_one(".schedule-episodes-table")
    if table is None:
        return []

    template = table.get("data-infinite-scroll-url-template-value")
    if not template or table.get("data-infinite-scroll-has-more-value") != "true":
        return []

    episodes: list[dict] = []
    headers = {"X-Requested-With": "XMLHttpRequest", "Referer": referer}

    for page in range(1, 11):  # запасной лимит, чтобы не уйти в бесконечность
        url = urljoin(BASE_URL, template.replace("__page__", str(page)))
        try:
            response = session.get(url, headers=headers, timeout=TIMEOUT)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError):
            break

        data = payload.get("data") or {}
        fragment = BeautifulSoup(data.get("content") or "", "html.parser")
        new_episodes = _parse_schedule_cells(fragment.find_all(recursive=False))
        episodes.extend(new_episodes)

        # Нашли вышедшую серию или страницы закончились — дальше не идём.
        if any(episode["released"] for episode in new_episodes) or data.get("endPage"):
            break

        time.sleep(delay)

    return episodes


# ---------------------------------------------------------------------------
# Страница конкретного аниме
# ---------------------------------------------------------------------------

def parse_fields(soup: BeautifulSoup) -> dict[str, BeautifulSoup]:
    """
    Возвращает пары «подпись → значение» из блока характеристик аниме.

    В вёрстке это соседние div'ы: подпись с классом g-col-5 и значение
    с классом g-col-7. Поэтому просто идём по детям контейнера парами.
    """
    fields: dict[str, BeautifulSoup] = {}
    container = soup.select_one(".entity-field")
    if container is None:
        return fields

    children = container.find_all(recursive=False)
    for label, value in zip(children, children[1:]):
        if "g-col-5" in label.get("class", []) and "g-col-7" in value.get("class", []):
            name = label.get_text(" ", strip=True)
            fields[name] = value
    return fields


def parse_anime(session: requests.Session, url: str, delay: float = REQUEST_DELAY) -> Anime | None:
    """Открывает страницу аниме и вытаскивает из неё нужные данные."""
    soup = get_soup(session, url)
    if soup is None:
        return None

    # --- JSON-LD: сайт кладёт в <script type="application/ld+json">
    # готовые метаданные (оригинальное название, рейтинг, описание).
    # Это удобнее, чем выковыривать их из HTML.
    ld: dict = {}
    ld_tag = soup.find("script", type="application/ld+json")
    if ld_tag and ld_tag.string:
        try:
            ld = json.loads(ld_tag.string)
        except json.JSONDecodeError:
            ld = {}

    # --- Название: <h1> на странице
    h1 = soup.select_one("h1")
    title = (h1.get_text(strip=True) if h1 else None) or ld.get("name") or "Без названия"

    # --- Постер (обложка)
    poster_img = soup.select_one(".entity__poster img")
    poster = poster_img.get("src") if poster_img else ld.get("image")

    # --- Характеристики (Статус, Эпизоды, Озвучка и т.д.)
    fields = parse_fields(soup)

    def field_text(name: str) -> str | None:
        element = fields.get(name)
        return element.get_text(" ", strip=True) if element is not None else None

    # Озвучки: это ссылки вида /anime/dubbing/<слаг> внутри поля «Озвучка».
    dubbings: list[Dubbing] = []
    dubbing_field = fields.get("Озвучка")
    if dubbing_field is not None:
        for link in dubbing_field.select('a[href^="/anime/dubbing/"]'):
            dubbings.append(
                Dubbing(
                    name=link.get_text(strip=True),
                    slug=link["href"].rstrip("/").split("/")[-1],  # например "aniliberty"
                    url=urljoin(BASE_URL, link["href"]),
                )
            )

    # Эпизоды: строка вида "7 / 18" (вышло / всего).
    episodes_aired = episodes_total = None
    episodes_text = field_text("Эпизоды")
    if episodes_text:
        parts = [part.strip() for part in episodes_text.split("/")]
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            episodes_aired, episodes_total = int(parts[0]), int(parts[1])

    # --- Вышедшие серии из таблицы серий (запланированные отбрасываются).
    episodes = parse_schedule(soup)
    released_episodes = [episode for episode in episodes if episode["released"]]

    if not released_episodes:
        # В видимой части таблицы одни запланированные — догружаем остальные.
        episodes += load_more_schedule(session, soup, referer=url, delay=delay)
        released_episodes = [episode for episode in episodes if episode["released"]]

    released_episode: ReleasedEpisode | None = None
    if released_episodes:
        episode = max(released_episodes, key=lambda item: item["number"] or 0)
        released_episode = ReleasedEpisode(
            number=episode["number"],
            title=episode["title"],
            date=episode["date"],
            date_text=episode["date_text"],
        )

    # Рейтинг из JSON-LD
    rating = ld.get("aggregateRating") or {}

    return Anime(
        title=title,
        original_title=ld.get("alternateName"),
        url=url,
        poster=poster,
        status=field_text("Статус"),
        type=field_text("Тип"),
        season=field_text("Сезон"),
        episodes_aired=episodes_aired,
        episodes_total=episodes_total,
        released_episode=released_episode,
        rating=rating.get("ratingValue"),
        rating_count=rating.get("ratingCount"),
        genres=field_text("Жанры"),
        dubbings=dubbings,
    )


# ---------------------------------------------------------------------------
# Основная логика
# ---------------------------------------------------------------------------

def find_anime(
    session: requests.Session,
    dubbings: tuple[str, ...] = ("aniliberty",),
    statuses: tuple[str, ...] = ("ongoing",),
    delay: float = REQUEST_DELAY,
) -> list[Anime]:
    """
    Возвращает аниме с указанным статусом, у которых есть нужная озвучка
    и уже вышла хотя бы одна серия.

    dubbings — слаги озвучек из URL /anime/dubbing/<слаг>
               (aniliberty, anilibria, anidub, ...)
    statuses — статусы из /anime/status/<статус>: ongoing, anons, released
    """
    results: list[Anime] = []
    seen: set[str] = set()

    for status in statuses:
        cards = collect_anime_cards(session, f"/anime/status/{status}", delay=delay)
        logger.info("[%s] найдено карточек в списке: %d", status, len(cards))

        for index, card in enumerate(cards, start=1):
            if card.url in seen:
                continue
            seen.add(card.url)

            anime = parse_anime(session, card.url, delay=delay)
            time.sleep(delay)
            if anime is None:
                continue

            has_dubbing = anime.has_dubbing(*dubbings)

            if not has_dubbing:
                verdict = "без нужной озвучки"
            elif anime.released_episode is None:
                verdict = "нет вышедших серий"
            else:
                verdict = "подходит"

            logger.info("  %2d/%d %s — %s", index, len(cards), anime.title, verdict)

            if has_dubbing and anime.released_episode is not None:
                results.append(anime)

    return results
