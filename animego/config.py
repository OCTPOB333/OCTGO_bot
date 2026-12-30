"""Настройки приложения.

Секреты (токен Telegram-бота) НЕ хранятся в коде: они читаются из переменных
окружения или из файла .env рядом с проектом. Файл .env добавлен в .gitignore
и не должен попадать в репозиторий/архивы.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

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


@dataclass(frozen=True)
class Settings:
    """Настройки Telegram-бота."""

    bot_token: str
    default_dubbing: str = "aniliberty"
    statuses: tuple[str, ...] = ("ongoing",)

    @property
    def excel_path(self) -> Path:
        """Общая Excel-таблица (та же, что создаёт консольный парсер)."""
        return BASE_DIR / f"anime_{self.default_dubbing}.xlsx"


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

    return Settings(bot_token=token, default_dubbing=dubbing, statuses=statuses)
