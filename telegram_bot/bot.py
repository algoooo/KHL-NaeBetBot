import os

from aiogram import Bot, Dispatcher, F, Router
from aiogram.fsm.storage.memory import SimpleEventIsolation
from dotenv import load_dotenv

from database.init_db import initialize_tables
from database.session import get_engine
from telegram_bot.routes import bet, bonus, profile


async def run():
    load_dotenv()
    dp = Dispatcher(events_isolation=SimpleEventIsolation())
    private = Router()
    private.message.filter(F.chat.type == "private")
    private.callback_query.filter(F.message.chat.type == "private")
    private.include_routers(profile.router, bonus.router, bet.router)
    dp.include_router(private)
    async with Bot(os.environ["BOT_TOKEN"]) as bot:
        try:
            await initialize_tables()
            await dp.start_polling(bot, close_bot_session=False)
        finally:
            await get_engine().dispose()
