"""Модели данных: то, что парсер возвращает, а Excel и бот используют."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any


@dataclass
class AnimeCard:
    """Краткая карточка аниме из списка (онгоинги и т.п.)."""

    title: str
    url: str
    poster: str | None = None


@dataclass
class Dubbing:
    """Озвучка аниме (ссылка вида /anime/dubbing/<slug>)."""

    name: str
    slug: str
    url: str


@dataclass
class ReleasedEpisode:
    """Последняя уже вышедшая серия (запланированные сюда не попадают)."""

    number: int
    title: str | None
    date: date
    date_text: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "title": self.title,
            "date": self.date.isoformat(),
            "date_text": self.date_text,
        }


@dataclass
class Anime:
    """Всё, что мы знаем об одном аниме со страницы animego.me."""

    title: str
    original_title: str | None
    url: str
    poster: str | None
    status: str | None
    type: str | None
    season: str | None
    episodes_aired: int | None
    episodes_total: int | None
    released_episode: ReleasedEpisode | None
    rating: float | None
    rating_count: int | None
    genres: str | None
    dubbings: list[Dubbing] = field(default_factory=list)

    def has_dubbing(self, *slugs: str) -> bool:
        """Есть ли у аниме хотя бы одна из указанных озвучек."""
        return any(dubbing.slug in slugs for dubbing in self.dubbings)

    def to_dict(self) -> dict[str, Any]:
        """Словарь для JSON-вывода."""
        return {
            "title": self.title,
            "original_title": self.original_title,
            "url": self.url,
            "poster": self.poster,
            "status": self.status,
            "type": self.type,
            "season": self.season,
            "episodes_aired": self.episodes_aired,
            "episodes_total": self.episodes_total,
            "released_episode": (
                self.released_episode.to_dict() if self.released_episode else None
            ),
            "rating": self.rating,
            "rating_count": self.rating_count,
            "genres": self.genres,
            "dubbings": [asdict(dubbing) for dubbing in self.dubbings],
        }
