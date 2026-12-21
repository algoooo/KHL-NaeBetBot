from aiogram import F, Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy import select

from database import crud
from database.models import Bet, Match
from database.session import get_session_factory
from telegram_bot.betting import ODDS, now_msk, parse_stake, place_bet
from telegram_bot.keyboards.keyboards import get_keyboard
from telegram_bot.tools.formatting import format_bet, format_match, team_labels
from telegram_bot.tools.message_helper import show

router = Router()
actions = get_keyboard({"Menu": "menu", "My bets": "bet_my", "Make another bet": "bet_make"})


class Betting(StatesGroup):
    stake = State()


def navigation(prefix, page, more):
    buttons = {}
    if page:
        buttons["Previous"] = f"{prefix}:{page - 1}"
    if more:
        buttons["Next"] = f"{prefix}:{page + 1}"
    buttons["Menu"] = "menu"
    return buttons


@router.callback_query(F.data.regexp(r"^bet_make(?::[0-9]{1,7})?$"))
async def make_bet(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    page = int(callback.data.partition(":")[2] or 0)
    query = (select(Match).where(~Match.is_ended, Match.scheduled_at > now_msk())
             .order_by(Match.scheduled_at, Match.ID).offset(page * 8).limit(9))
    async with get_session_factory()() as session:
        games = list(await session.scalars(query))
    buttons = {f"{game.ID}. {format_match(game)}": f"game:{game.ID}" for game in games[:8]}
    buttons.update(navigation("bet_make", page, len(games) > 8))
    title = "Choose a match (MSK)" if games else "No upcoming matches."
    await show(callback, title, get_keyboard(buttons))


@router.callback_query(F.data.regexp(r"^(game|pick):[0-9]{1,10}(:[A-Z_]+:[A-Z0-9.]+)?$"))
async def choose(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    action, key, *selection = callback.data.split(":")
    async with get_session_factory()() as session:
        game = await crud.get_match(session, int(key))
        user = await crud.get_user(session, callback.from_user.id)
    if not user:
        return await show(callback, "Use /start to create a profile.")
    if not game or game.is_ended or game.scheduled_at <= now_msk():
        return await show(callback, "Betting has closed for this match.", actions)

    teams = team_labels(game)
    buttons = {}
    for kind, prices in ODDS.items():
        for arg, price in prices.items():
            label = f"{kind.value} {teams.get(arg, arg)} × {price:.2f}"
            buttons[label] = f"pick:{key}:{kind.name}:{arg}"
            if action == "pick" and selection == [kind.name, arg]:
                await state.set_data(dict(match_id=game.ID, market=kind.name, arg=arg))
                await state.set_state(Betting.stake)
                return await show(
                    callback,
                    f"{format_match(game)}\n{label}\nBalance: {user.balance:.2f}\nSend your stake to place the bet.",
                    get_keyboard({"Back": f"game:{key}", "Cancel": "menu"}),
                )
    buttons.update({"Matches": "bet_make", "Menu": "menu"})
    await show(callback, f"{format_match(game)}\nChoose an outcome", get_keyboard(buttons))


@router.message(Betting.stake)
async def submit(message: types.Message, state: FSMContext):
    stake = parse_stake(message.text)
    if stake is None:
        return await message.answer("Enter a positive amount with up to two decimal places.",
                                    reply_markup=get_keyboard({"Cancel": "menu"}))
    data = await state.get_data()
    async with get_session_factory().begin() as session:
        result = await place_bet(session, message.from_user.id, stake=stake, **data)
    await state.clear()
    await message.answer(result, reply_markup=actions)


@router.callback_query(F.data.regexp(r"^bet_my(?::[0-9]{1,7})?$"))
async def my_bets(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    page = int(callback.data.partition(":")[2] or 0)
    query = (select(Bet).where(Bet.user_id == callback.from_user.id)
             .order_by(Bet.ID.desc()).offset(page * 4).limit(5))
    async with get_session_factory()() as session:
        bets = list(await session.scalars(query))
    buttons = navigation("bet_my", page, len(bets) > 4)
    buttons["Make another bet"] = "bet_make"
    text = "\n\n".join(map(format_bet, bets[:4])) or "No bets yet."
    await show(callback, text, get_keyboard(buttons))
