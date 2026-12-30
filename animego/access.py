"""Контроль доступа к боту и ограничение частоты команд.

Три независимых механизма (настраиваются в .env):
    1. Белый список ALLOWED_USER_IDS — если заполнен, бот отвечает только этим ID.
    2. COMMAND_COOLDOWN_SECONDS — пауза между /anime и /excel для одного пользователя.
    3. MAX_USERS — в публичном режиме (белый список пуст) ограничивает общее число
       разных пользователей, которым бот вообще отвечает. Уже допущенные
       пользователи при достижении лимита не блокируются.
"""

from __future__ import annotations

import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


class AccessControl:
    """Проверяет, можно ли пользователю пользоваться ботом, и считает cooldown."""

    def __init__(
        self,
        db_path: str | Path,
        allowed_user_ids: frozenset[int] = frozenset(),
        max_users: int = 0,
        cooldown_seconds: int = 60,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.allowed_user_ids = frozenset(allowed_user_ids)
        self.max_users = max_users
        self.cooldown_seconds = cooldown_seconds
        # Время последней тяжёлой команды (/anime, /excel) по пользователям.
        # Храним в памяти: после перезапуска бота пауза просто сбрасывается.
        self._last_command: dict[int, float] = {}

        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    # ------------------------------------------------------------------
    # Доступ
    # ------------------------------------------------------------------
    def check_and_register(self, user_id: int) -> bool:
        """
        Можно ли этому пользователю пользоваться ботом.

        - Если задан белый список — разрешены только ID из него.
        - Если белый список пуст (публичный режим) и задан MAX_USERS —
          новый пользователь допускается, пока известных пользователей меньше лимита;
          уже допущенные пользователи проходят всегда.
        Разрешённый пользователь запоминается в таблице users (для MAX_USERS).
        """
        if self.allowed_user_ids:
            return user_id in self.allowed_user_ids

        if self.max_users > 0 and not self._is_known(user_id):
            if self.known_users_count() >= self.max_users:
                return False

        self._touch_user(user_id)
        return True

    def _is_known(self, user_id: int) -> bool:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT 1 FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()
            return row is not None

    def _touch_user(self, user_id: int) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                INSERT INTO users (user_id, first_seen, last_seen) VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET last_seen = excluded.last_seen
                """,
                (user_id, now, now),
            )

    def known_users_count(self) -> int:
        """Сколько разных пользователей бот уже видел (для MAX_USERS)."""
        with closing(self._connect()) as connection:
            row = connection.execute("SELECT COUNT(*) AS total FROM users").fetchone()
            return int(row["total"])

    # ------------------------------------------------------------------
    # Пауза между тяжёлыми командами
    # ------------------------------------------------------------------
    def cooldown_remaining(self, user_id: int, now: float | None = None) -> float:
        """Сколько секунд ещё нельзя запускать /anime или /excel (0 — можно)."""
        if self.cooldown_seconds <= 0:
            return 0.0
        last = self._last_command.get(user_id)
        if last is None:
            return 0.0
        current = time.monotonic() if now is None else now
        return max(0.0, self.cooldown_seconds - (current - last))

    def mark_command(self, user_id: int, now: float | None = None) -> None:
        """Запоминает, что пользователь только что запустил тяжёлую команду."""
        self._last_command[user_id] = time.monotonic() if now is None else now
