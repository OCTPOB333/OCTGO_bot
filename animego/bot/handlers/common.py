"""Общие команды: /start, /help и кнопка «Помощь»."""

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from animego.bot import keyboards, texts
from animego.config import Settings

router = Router(name="common")


@router.message(CommandStart())
async def cmd_start(message: Message, settings: Settings) -> None:
    await message.answer(
        texts.start_text(settings.default_dubbing),
        reply_markup=keyboards.main_menu(),
    )


@router.message(Command("help"))
@router.message(F.text == keyboards.BTN_HELP)
async def cmd_help(message: Message) -> None:
    await message.answer(texts.HELP_TEXT, reply_markup=keyboards.main_menu())
