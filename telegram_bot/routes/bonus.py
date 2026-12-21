from aiogram import F, Router, types
from aiogram.fsm.context import FSMContext

from database.models import User
from database.session import get_session_factory
from telegram_bot.keyboards.keyboards import profile_kb
from telegram_bot.tools.message_helper import show
from telegram_bot.betting import now_msk

router = Router()


@router.callback_query(F.data == "bonus")
async def bonus(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    async with get_session_factory().begin() as session:
        user = await session.get(User, callback.from_user.id, with_for_update=True)
        if user is None:
            text = "Use /start to create a profile."
        elif user.last_bonus == now_msk().date():
            text = "⏳ Already claimed today. Come back after midnight MSK."
        else:
            user.last_bonus = now_msk().date()
            user.balance = round(user.balance + 100, 2)
            text = "💰 Daily bonus credited (+100)."
    await show(callback, f"{text}\n\n{user}" if user else text, profile_kb if user else None)
