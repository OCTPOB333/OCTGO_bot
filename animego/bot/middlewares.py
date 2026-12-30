"""Middleware проверки доступа: пускает к обработчикам только разрешённых пользователей."""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from animego.access import AccessControl
from animego.bot import texts

logger = logging.getLogger(__name__)


class AccessMiddleware(BaseMiddleware):
    """
    Стоит перед всеми обработчиками сообщений и нажатий на кнопки.

    Берёт AccessControl из workflow_data (data["access"]), проверяет
    пользователя и либо пускает дальше, либо вежливо отказывает и пишет в лог.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        access: AccessControl | None = data.get("access")
        user = getattr(event, "from_user", None)

        if access is None or user is None:
            return await handler(event, data)

        if access.check_and_register(user.id):
            return await handler(event, data)

        logger.warning(
            "Отказано в доступе: id=%s username=@%s (%s)",
            user.id,
            user.username or "-",
            "не входит в ALLOWED_USER_IDS" if access.allowed_user_ids else "достигнут лимит MAX_USERS",
        )
        denied_text = texts.access_denied_text(user.id)

        if isinstance(event, CallbackQuery):
            await event.answer("⛔ Доступ к боту ограничен", show_alert=True)
        elif isinstance(event, Message):
            await event.answer(denied_text)

        return None
