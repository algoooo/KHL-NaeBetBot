import asyncio
import logging
import os
from contextlib import suppress

from aiogram import Dispatcher, F, Router
from telegram_bot.client import create_bot
from aiogram.fsm.storage.memory import SimpleEventIsolation
from dotenv import load_dotenv

from database.init_db import initialize_tables
from database.session import get_engine
from telegram_bot.import_games import watch_games
from telegram_bot.routes import bet, bonus, profile


async def run():
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    interval = int(os.getenv("KHL_REFRESH_SECONDS", "300"))
    if interval <= 0:
        raise ValueError("KHL_REFRESH_SECONDS must be positive")
    dp = Dispatcher(events_isolation=SimpleEventIsolation())
    private = Router()
    private.message.filter(F.chat.type == "private")
    private.callback_query.filter(F.message.chat.type == "private")
    private.include_routers(profile.router, bonus.router, bet.router)
    dp.include_router(private)
    async with create_bot() as bot:
        try:
            await initialize_tables()
            worker = asyncio.create_task(watch_games(interval, bot))
            try:
                await dp.start_polling(bot, close_bot_session=False)
            finally:
                worker.cancel()
                with suppress(asyncio.CancelledError):
                    await worker
        finally:
            await get_engine().dispose()
