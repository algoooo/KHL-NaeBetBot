from aiogram.exceptions import TelegramBadRequest, TelegramAPIError
from aiogram.types import Message, InlineKeyboardMarkup
from telegram_bot.bot import bot

async def update_message(
        chat_id: int,
        message_id: int,
        new_text: str,
        new_kb: InlineKeyboardMarkup | None,
) -> Message | None:
    try:
        await bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=new_text)
        await bot.edit_message_reply_markup(chat_id=chat_id, message_id=message_id, reply_markup=new_kb)
        return None

    except TelegramBadRequest, TelegramAPIError:
        message = await bot.send_message(chat_id=chat_id, text=new_text, reply_markup=new_kb)
        return message