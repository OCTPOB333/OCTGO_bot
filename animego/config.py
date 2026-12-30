"""Настройки приложения.

Секреты (токен Telegram-бота) НЕ хранятся в коде: они читаются из переменных
окружения или из файла .env рядом с проектом. Файл .env добавлен в .gitignore
и не должен попадать в репозиторий/архивы.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    from dotenv import load_dotenv
except ImportError:  # .env не обязателен, если переменные заданы в окружении
    def load_dotenv(*args, **kwargs) -> bool:  # type: ignore[misc]
        return False

# Корень проекта (папка, где лежат parser_animeGO.py и run_bot.py)
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

# Значения-заглушки из .env.example — с ними бот не запускаем.
load_dotenv(ENV_FILE)

TOKEN_PLACEHOLDERS = {
    "",
    "PASTE_YOUR_BOT_TOKEN_HERE",
    "PUT_YOUR_BOT_TOKEN_HERE",
    "YOUR_BOT_TOKEN",
}


class ConfigError(RuntimeError):
    """Ошибка в настройках (например, не задан или неверен токен бота)."""


def _parse_bool(value: str | None, default: bool) -> bool:
    """«true/1/yes/on/да» -> True, «false/0/no/off/нет» -> False, пусто -> default."""
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "да", "вкл"}


def _parse_time(value: str | None, default: time) -> time:
    """«23:30» -> time(23, 30). При ошибке — понятное исключение ConfigError."""
    raw = (value or "").strip()
    if not raw:
        return default
    parts = raw.split(":")
    try:
        if len(parts) != 2:
            raise ValueError
        return time(int(parts[0]), int(parts[1]))
    except ValueError as error:
        raise ConfigError(
            f"Неверное время DAILY_UPDATE_TIME={raw!r}: ожидается формат ЧЧ:ММ, например 23:30."
        ) from error


@dataclass(frozen=True)
class Settings:
    """Настройки Telegram-бота и ежедневного обновления."""

    bot_token: str
    default_dubbing: str = "aniliberty"
    statuses: tuple[str, ...] = ("ongoing",)
    # Общая Excel-таблица (та же, что создаёт консольный парсер).
    excel_path: Path = BASE_DIR / "anime_aniliberty.xlsx"
    # Ежедневное автообновление таблицы: по умолчанию выключено.
    daily_update_enabled: bool = False
    daily_update_time: time = time(23, 30)
    timezone: str = "Europe/Moscow"
    # Папка с данными бота (база подписчиков на уведомления и т.п.).
    data_dir: Path = field(default_factory=lambda: BASE_DIR / "data")

    @property
    def subscribers_db(self) -> Path:
        """Файл базы подписчиков на ежедневные уведомления."""
        return self.data_dir / "subscribers.db"


def load_settings() -> Settings:
    """Читает настройки из окружения / .env и проверяет их."""
    token = os.getenv("BOT_TOKEN", "").strip()
    if token in TOKEN_PLACEHOLDERS:
        raise ConfigError(
            "Не задан токен Telegram-бота. Открой файл .env рядом с кодом и впиши "
            "токен от @BotFather в строку BOT_TOKEN=... (либо передай переменную "
            "окружения BOT_TOKEN)."
        )
    if ":" not in token:
        raise ConfigError(
            "BOT_TOKEN не похож на токен Telegram-бота (ожидается формат 123456:ABC...). "
            "Проверь файл .env."
        )

    dubbing = os.getenv("DEFAULT_DUBBING", "aniliberty").strip() or "aniliberty"
    statuses = tuple(
        status.strip() for status in os.getenv("STATUSES", "ongoing").split(",") if status.strip()
    ) or ("ongoing",)

    daily_enabled = _parse_bool(os.getenv("DAILY_UPDATE_ENABLED"), False)
    daily_time = _parse_time(os.getenv("DAILY_UPDATE_TIME"), time(23, 30))

    timezone = os.getenv("TIMEZONE", "Europe/Moscow").strip() or "Europe/Moscow"
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ConfigError(
            f"Неизвестный часовой пояс TIMEZONE={timezone!r}. "
            "Примеры: Europe/Moscow, Europe/Kaliningrad, Asia/Yekaterinburg."
        ) from error

    return Settings(
        bot_token=token,
        default_dubbing=dubbing,
        statuses=statuses,
        excel_path=BASE_DIR / f"anime_{dubbing}.xlsx",
        daily_update_enabled=daily_enabled,
        daily_update_time=daily_time,
        timezone=timezone,
    )
