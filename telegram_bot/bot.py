from aiogram import Bot, Router, Dispatcher

from dotenv import load_dotenv
import os

load_dotenv()

bot = os.getenv("BOT_TOKEN", "NO TOKEN FOUND IN .ENV")

dp = Dispatcher()

