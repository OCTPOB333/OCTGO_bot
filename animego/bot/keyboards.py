"""Клавиатуры бота. Тексты кнопок используются и в фильтрах обработчиков."""

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_ANIME = "🎬 Онгоинги"
BTN_EXCEL = "📊 Скачать Excel"
BTN_HELP = "ℹ️ Помощь"


def main_menu() -> ReplyKeyboardMarkup:
    """Главное меню бота (Reply-кнопки под полем ввода)."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_ANIME)],
            [KeyboardButton(text=BTN_EXCEL), KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выбери действие или введи команду",
    )
