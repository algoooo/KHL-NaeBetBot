from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message


async def delete_input(message: Message):
    try:
        await message.delete()
    except TelegramBadRequest:
        # A missing or undeletable input must not interrupt the conversation.
        pass


async def edit(message: Message, message_id: int, text: str, keyboard):
    try:
        return await message.bot.edit_message_text(
            chat_id=message.chat.id, message_id=message_id, text=text, reply_markup=keyboard, parse_mode="HTML"
        )
    except TelegramBadRequest as exc:
        if "message is not modified" in exc.message:
            return None
        return await message.answer(text, reply_markup=keyboard, parse_mode="HTML")


async def show(callback: CallbackQuery, text: str, keyboard: InlineKeyboardMarkup | None = None,
               *, parse_mode: str | None = None):
    await callback.answer()
    try:
        return await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=parse_mode)
    except TelegramBadRequest as exc:
        if "message is not modified" in exc.message:
            return callback.message
        return await callback.message.answer(text, reply_markup=keyboard, parse_mode=parse_mode)
