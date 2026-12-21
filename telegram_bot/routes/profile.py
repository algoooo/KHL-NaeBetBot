from datetime import timedelta

from aiogram import F, Router, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext

from database import crud
from database.models import ProfileCooldown
from database.session import get_session_factory
from telegram_bot.betting import now_msk
from telegram_bot.keyboards.keyboards import get_keyboard, profile_kb
from telegram_bot.tools.message_helper import delete_input, show

router = Router()


@router.message(CommandStart())
async def start_profile(message: types.Message, state: FSMContext):
    await state.clear()
    sender = message.from_user
    async with get_session_factory().begin() as session:
        user = await crud.get_user(session, sender.id)
        if user is None:
            cooldown = await session.get(ProfileCooldown, sender.id, with_for_update=True)
            if cooldown and cooldown.expires_at > now_msk():
                text = f"You can create a new profile on {cooldown.expires_at:%d.%m.%Y at %H:%M:%S} MSK."
            else:
                if cooldown:
                    await session.delete(cooldown)
                user = await crud.create_user(session, telegram_id=sender.id, username=sender.username or "User")
    await message.answer(str(user) if user else text, reply_markup=profile_kb if user else None)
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
async def confirm_deletion(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    sent = await show(
        callback,
        "Delete your profile, balance and all bets? You’ll have to wait 24 hours to register again.",
        get_keyboard({"Delete permanently": "profile_delete_confirm", "Keep profile": "menu"}),
    )
    await state.update_data(delete_prompt=sent.message_id)


@router.callback_query(F.data == "profile_delete_confirm")
async def delete_profile(callback: types.CallbackQuery, state: FSMContext):
    if (await state.get_data()).get("delete_prompt") != callback.message.message_id:
        return await callback.answer("This confirmation has expired.")
    await state.clear()
    async with get_session_factory().begin() as session:
        deleted = await crud.delete_user(session, callback.from_user.id)
        if deleted:
            deadline = now_msk() + timedelta(hours=24)
            session.add(ProfileCooldown(telegram_id=callback.from_user.id, expires_at=deadline))
    text = (f"Profile deleted. You can register again on {deadline:%d.%m.%Y at %H:%M:%S} MSK."
            if deleted else "Profile already deleted.")
    await show(callback, text)
