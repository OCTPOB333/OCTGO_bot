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


def _parse_non_negative_int(value: str | None, name: str, default: int) -> int:
    """«60» -> 60, пусто -> default, отрицательное/не число -> ConfigError."""
    raw = (value or "").strip()
    if not raw:
        return default
    try:
        number = int(raw)
    except ValueError as error:
        raise ConfigError(f"Неверное значение {name}={raw!r}: ожидается целое число.") from error
    if number < 0:
        raise ConfigError(f"Неверное значение {name}={raw!r}: число не может быть отрицательным.")
    return number


def _parse_user_ids(value: str | None) -> frozenset[int]:
    """«123, 456» -> frozenset({123, 456}). Пусто -> пустое множество (доступ всем)."""
    raw = (value or "").strip()
    if not raw:
        return frozenset()
    ids: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.add(int(part))
        except ValueError as error:
            raise ConfigError(
                f"Неверное значение ALLOWED_USER_IDS={raw!r}: ожидаются Telegram ID "
                "через запятую, например 123456789,987654321."
            ) from error
    return frozenset(ids)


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
    # Доступ и ограничения нагрузки:
    # пусто — бот открыт всем; заполнено — только этим Telegram ID.
    allowed_user_ids: frozenset[int] = frozenset()
    # Пауза между /anime и /excel для одного пользователя (0 — без паузы).
    command_cooldown_seconds: int = 60
    # Публичный режим: максимум разных пользователей (0 — без лимита).
    max_users: int = 0
    # Максимум подписчиков на ежедневные уведомления (0 — без лимита).
    max_subscribers: int = 0

    @property
    def subscribers_db(self) -> Path:
        """Файл базы подписчиков на ежедневные уведомления."""
        return self.data_dir / "subscribers.db"


def _parse_excel_dir() -> Path:
    """
    Папка для Excel-таблицы: переменная EXCEL_DIR (пусто — рядом с кодом).
    Относительный путь считается от корня проекта.
    Нужна, чтобы в Docker/на сервере таблица лежала в постоянном томе (например, /app/excel).
    """
    raw = os.getenv("EXCEL_DIR", "").strip()
    if not raw:
        return BASE_DIR
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = (BASE_DIR / path).resolve()
    return path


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

    excel_dir = _parse_excel_dir()

    return Settings(
        bot_token=token,
        default_dubbing=dubbing,
        statuses=statuses,
        excel_path=excel_dir / f"anime_{dubbing}.xlsx",
        daily_update_enabled=daily_enabled,
        daily_update_time=daily_time,
        timezone=timezone,
        allowed_user_ids=_parse_user_ids(os.getenv("ALLOWED_USER_IDS")),
        command_cooldown_seconds=_parse_non_negative_int(
            os.getenv("COMMAND_COOLDOWN_SECONDS"), "COMMAND_COOLDOWN_SECONDS", 60
        ),
        max_users=_parse_non_negative_int(os.getenv("MAX_USERS"), "MAX_USERS", 0),
        max_subscribers=_parse_non_negative_int(
            os.getenv("MAX_SUBSCRIBERS"), "MAX_SUBSCRIBERS", 0
        ),
    )
