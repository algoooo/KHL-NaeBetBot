import os

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession


def create_bot():
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("Set BOT_TOKEN in .env to send Telegram messages")
    proxy = os.getenv("TELEGRAM_PROXY", "socks5://127.0.0.1:12334")
    return Bot(token, session=AiohttpSession(proxy=proxy))
