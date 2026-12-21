from aiogram import F, Router, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext

from database import crud
from database.session import get_session_factory
from telegram_bot.keyboards.keyboards import profile_kb
from telegram_bot.tools.message_helper import delete_input, show

router = Router()


@router.message(CommandStart())
async def start_profile(message: types.Message, state: FSMContext):
    await state.clear()
    sender = message.from_user
    async with get_session_factory().begin() as session:
        user = await crud.get_user(session, sender.id)
        if user is None:
            user = await crud.create_user(session, telegram_id=sender.id, username=sender.username or "User")
    await message.answer(str(user), reply_markup=profile_kb)
    await delete_input(message)


@router.callback_query(F.data == "menu")
async def menu(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    async with get_session_factory()() as session:
        user = await crud.get_user(session, callback.from_user.id)
    if user is None:
        return await show(callback, "Use /start to create a profile.")
    await show(callback, str(user), profile_kb)


@router.callback_query(F.data == "profile_delete")
async def delete_profile(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    async with get_session_factory().begin() as session:
        await crud.delete_user(session, callback.from_user.id)
    await show(callback, "Profile deleted!")
