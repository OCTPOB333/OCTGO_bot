"""Клавиатуры бота. Тексты кнопок используются и в фильтрах обработчиков."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

BTN_ANIME = "🎬 Онгоинги"
BTN_EXCEL = "📊 Скачать Excel"
BTN_NOTIFY = "🔔 Уведомления"
BTN_HELP = "ℹ️ Помощь"


def main_menu() -> ReplyKeyboardMarkup:
    """Главное меню бота (Reply-кнопки под полем ввода)."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_ANIME)],
            [KeyboardButton(text=BTN_EXCEL), KeyboardButton(text=BTN_NOTIFY)],
            [KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выбери действие или введи команду",
    )


def notifications_inline(subscribed: bool) -> InlineKeyboardMarkup:
    """Кнопка под сообщением о статусе уведомлений: включить или выключить."""
    if subscribed:
        button = InlineKeyboardButton(
            text="🔕 Выключить уведомления", callback_data="notify:off"
        )
    else:
        button = InlineKeyboardButton(
            text="🔔 Включить уведомления", callback_data="notify:on"
        )
    return InlineKeyboardMarkup(inline_keyboard=[[button]])
