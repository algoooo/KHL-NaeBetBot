import asyncio
import logging
import os
from contextlib import suppress

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.fsm.storage.memory import SimpleEventIsolation
from dotenv import load_dotenv

from database.init_db import initialize_tables
from database.session import get_engine
from telegram_bot.import_games import watch_games
from telegram_bot.routes import bet, bonus, profile


async def run():
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("Set BOT_TOKEN in .env to start Telegram polling")
    interval = int(os.getenv("KHL_REFRESH_SECONDS", "300"))
    if interval <= 0:
        raise ValueError("KHL_REFRESH_SECONDS must be positive")
    proxy = os.getenv("TELEGRAM_PROXY", "socks5://127.0.0.1:12334")
    dp = Dispatcher(events_isolation=SimpleEventIsolation())
    private = Router()
    private.message.filter(F.chat.type == "private")
    private.callback_query.filter(F.message.chat.type == "private")
    private.include_routers(profile.router, bonus.router, bet.router)
    dp.include_router(private)
    async with Bot(token, session=AiohttpSession(proxy=proxy)) as bot:
        try:
            await initialize_tables()
            worker = asyncio.create_task(watch_games(interval))
            try:
                await dp.start_polling(bot, close_bot_session=False)
            finally:
                worker.cancel()
                with suppress(asyncio.CancelledError):
                    await worker
        finally:
            await get_engine().dispose()
