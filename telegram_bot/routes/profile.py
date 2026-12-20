from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from database.session import get_session_factory
from database.crud import crud
from database.models.user import User

from telegram_bot.keyboards import keyboards
from telegram_bot.tools import message_helper as helper
router = Router()

@router.message(Command('start'))
async def start_profile(message: types.Message, state: FSMContext):

    # Get or create user
    async with get_session_factory().begin() as session:
        user: User | None = await crud.get_user(session=session, telegram_id=message.chat.id)
        if user is None:
            user: User = await crud.create_user(
                session,
                telegram_id=message.chat.id,
                username=message.from_user.username if message.from_user.username else "User",
            )
            await session.refresh(user)

    # Get text & keyboard
    message_text = user.__str__()
    kb = keyboards.profile_kb

    # Reply to user, delete their message & save message id for future edition in state
    sent_message = await message.answer(message_text, reply_markup=kb)
    await state.update_data({"message": sent_message.message_id})
    await message.delete()
    return

@router.callback_query(F.data=="profile_delete")
async def delete_profile(callback: types.CallbackQuery, state: FSMContext):

    # Delete user
    async with get_session_factory().begin() as session:
        await crud.delete_user(session, callback.from_user.id)

    prev_msg = (await state.get_data()).get('message', "error")

    await callback.answer()

    msg = await helper.update_message(
        chat_id=callback.from_user.id,
        message_id=prev_msg,
        new_text="Profile deleted!",
        new_kb=None
    )

    await state.update_data({"message": msg.message_id})

