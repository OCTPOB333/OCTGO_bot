"""Хранилище подписчиков на ежедневные уведомления (SQLite из стандартной библиотеки).

Подписка у каждого пользователя своя и по умолчанию ВЫКЛЮЧЕНА: бот добавляет
человека сюда только после команды /subscribe или нажатия кнопки «Включить»,
а /unsubscribe или «Выключить» — удаляет.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


class SubscriberStore:
    """Кто хочет получать сообщение после ежедневного обновления таблицы."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS subscribers (
                    user_id INTEGER PRIMARY KEY,
                    chat_id INTEGER NOT NULL,
                    subscribed_at TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def subscribe(self, user_id: int, chat_id: int) -> bool:
        """Включает уведомления. True — подписка новая, False — уже была включена."""
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO subscribers (user_id, chat_id, subscribed_at) "
                "VALUES (?, ?, ?)",
                (user_id, chat_id, datetime.now(timezone.utc).isoformat(timespec="seconds")),
            )
            return cursor.rowcount > 0

    def unsubscribe(self, user_id: int) -> bool:
        """Выключает уведомления. True — подписка была и её удалили."""
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute("DELETE FROM subscribers WHERE user_id = ?", (user_id,))
            return cursor.rowcount > 0

    def is_subscribed(self, user_id: int) -> bool:
        """Включены ли уведомления у этого пользователя."""
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT 1 FROM subscribers WHERE user_id = ?", (user_id,)
            ).fetchone()
            return row is not None

    def subscribers(self) -> list[tuple[int, int]]:
        """Пары (user_id, chat_id) всех подписчиков в порядке подписки."""
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT user_id, chat_id FROM subscribers ORDER BY subscribed_at, user_id"
            ).fetchall()
            return [(int(row["user_id"]), int(row["chat_id"])) for row in rows]

    def chat_ids(self) -> list[int]:
        """Чаты всех подписчиков — кому отправлять уведомление."""
        return [chat_id for _, chat_id in self.subscribers()]

    def remove_chat(self, chat_id: int) -> int:
        """Удаляет подписки для чата (например, если пользователь заблокировал бота)."""
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute("DELETE FROM subscribers WHERE chat_id = ?", (chat_id,))
            return cursor.rowcount

    def count(self) -> int:
        """Сколько пользователей подписано на уведомления."""
        with closing(self._connect()) as connection:
            row = connection.execute("SELECT COUNT(*) AS total FROM subscribers").fetchone()
            return int(row["total"])
