"""Уведомления о ежедневном обновлении: /notifications, /subscribe, /unsubscribe, кнопки."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from animego.bot import keyboards, texts
from animego.config import Settings
from animego.subscribers import SubscriberStore

router = Router(name="notifications")


def _subscribe(
    subscribers: SubscriberStore,
    settings: Settings,
    user_id: int,
    chat_id: int,
) -> bool:
    """
    Подписывает пользователя с учётом лимита MAX_SUBSCRIBERS.
    True — подписка есть (была или только что включена), False — достигнут лимит.
    """
    if subscribers.is_subscribed(user_id):
        return True
    if settings.max_subscribers > 0 and subscribers.count() >= settings.max_subscribers:
        return False
    subscribers.subscribe(user_id, chat_id)
    return True


@router.message(Command("notifications"))
@router.message(F.text == keyboards.BTN_NOTIFY)
async def cmd_notifications(
    message: Message, settings: Settings, subscribers: SubscriberStore
) -> None:
    """Показывает, включены ли уведомления, и кнопку для переключения."""
    if message.from_user is None:
        return
    subscribed = subscribers.is_subscribed(message.from_user.id)
    await message.answer(
        texts.notifications_text(subscribed, settings),
        reply_markup=keyboards.notifications_inline(subscribed),
    )


@router.message(Command("subscribe"))
async def cmd_subscribe(
    message: Message, settings: Settings, subscribers: SubscriberStore
) -> None:
    """Включает ежедневные уведомления для этого пользователя."""
    if message.from_user is None:
        return
    if not _subscribe(subscribers, settings, message.from_user.id, message.chat.id):
        await message.answer(texts.subscribers_limit_text(settings.max_subscribers))
        return
    await message.answer(
        texts.notifications_text(True, settings),
        reply_markup=keyboards.notifications_inline(True),
    )


@router.message(Command("unsubscribe"))
async def cmd_unsubscribe(
    message: Message, settings: Settings, subscribers: SubscriberStore
) -> None:
    """Выключает ежедневные уведомления для этого пользователя."""
    if message.from_user is None:
        return
    subscribers.unsubscribe(message.from_user.id)
    await message.answer(
        texts.notifications_text(False, settings),
        reply_markup=keyboards.notifications_inline(False),
    )


@router.callback_query(F.data.in_({"notify:on", "notify:off"}))
async def cb_toggle_notifications(
    callback: CallbackQuery, settings: Settings, subscribers: SubscriberStore
) -> None:
    """Нажатие на инлайн-кнопку «Включить/Выключить уведомления»."""
    if callback.from_user is None or callback.message is None:
        await callback.answer()
        return

    if callback.data == "notify:on":
        if not _subscribe(subscribers, settings, callback.from_user.id, callback.message.chat.id):
            await callback.answer(
                texts.subscribers_limit_text(settings.max_subscribers), show_alert=True
            )
            return
        subscribed = True
        answer = "Уведомления включены"
    else:
        subscribers.unsubscribe(callback.from_user.id)
        subscribed = False
        answer = "Уведомления выключены"

    await callback.message.edit_text(
        texts.notifications_text(subscribed, settings),
        reply_markup=keyboards.notifications_inline(subscribed),
    )
    await callback.answer(answer)
