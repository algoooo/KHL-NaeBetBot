from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup


async def show(callback: CallbackQuery, text: str, keyboard: InlineKeyboardMarkup | None = None):
    await callback.answer()
    try:
        await callback.message.edit_text(text, reply_markup=keyboard)
    except TelegramBadRequest as exc:
        if "message is not modified" not in exc.message:
            await callback.message.answer(text, reply_markup=keyboard)
