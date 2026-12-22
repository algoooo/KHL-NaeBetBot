from datetime import datetime, time, timedelta
from html import escape
from secrets import token_hex

from aiogram import F, Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy import func, select

from database import crud
from database.models import Bet, BetStatus, BetType, Match
from database.session import get_session_factory
from telegram_bot import live
from telegram_bot.betting import ODDS, betting_open, cancel_bet, now_msk, parse_stake, place_bet
from telegram_bot.keyboards.keyboards import get_keyboard, match_row, stake_keyboard, team_button
from telegram_bot.tools.formatting import argument, format_history, format_match
from telegram_bot.tools.message_helper import delete_input, edit, show

router = Router()
actions = get_keyboard({"☰ Menu": "menu", "👉 My bets": "bet_my", "🔀 Make another bet": "bet_make"})


class Betting(StatesGroup):
    stake = State()


@router.callback_query(F.data.in_({"bet_make", "bet_make:0", "bet_make:1"}))
async def make_bet(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    now = now_msk()
    today = now.date()
    tomorrow = today + timedelta(days=1)
    end = datetime.combine(tomorrow + timedelta(days=1), time.min)
    query = (select(Match).where(~Match.is_ended, Match.scheduled_at > now,
                                 Match.scheduled_at < end)
             .order_by(Match.scheduled_at, Match.ID))
    by_day = {today: [], tomorrow: []}
    async with get_session_factory()() as session:
        for game in await session.scalars(query):
            by_day[game.scheduled_at.date()].append(game)

    if not any(by_day.values()):
        return await show(callback, "❌ No upcoming matches today or tomorrow.",
                          get_keyboard({"☰ Menu": "menu"}))

    day = tomorrow if callback.data == "bet_make:1" else today
    if not by_day[day]:
        day = tomorrow if day == today else today
    buttons = {}
    if all(by_day.values()):
        if day == tomorrow:
            buttons["‹ Today"] = "bet_make"
        else:
            buttons["Tomorrow ›"] = "bet_make:1"
    buttons["☰ Menu"] = "menu"
    keyboard = get_keyboard(buttons)
    keyboard.inline_keyboard[:0] = [match_row(game) for game in by_day[day]]
    await show(callback, f"Choose a match · {day:%d.%m}", keyboard)


@router.callback_query(F.data.regexp(r"^(game|market|pick):[0-9]{1,10}(:[A-Z_]+(:[A-Z0-9._]+)?)?$"))
async def choose(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    action, key, *selection = callback.data.split(":")
    async with get_session_factory()() as session:
        game = await crud.get_match(session, int(key))
        user = await crud.get_user(session, callback.from_user.id)
    if not user:
        return await show(callback, "Use /start to create a profile.")
    now = now_msk()
    if not betting_open(game, now):
        return await show(callback, "🔒 Betting is closed for this match.", actions)

    title = format_match(game)
    if action == "game":
        buttons = {kind.value: f"market:{key}:{kind.name}" for kind in ODDS}
        buttons["⬅️ Back"] = "bet_make:1" if game.scheduled_at.date() > now.date() else "bet_make"
        buttons["☰ Menu"] = "menu"
        return await show(callback, f"{title}\nChoose a bet type", get_keyboard(buttons), parse_mode="HTML")

    kind = BetType.__members__.get(selection[0]) if selection else None
    if kind not in ODDS:
        return await show(callback, "This market is unavailable.", actions)
    prices = ODDS[kind]
    if action == "market":
        keyboard = get_keyboard({"⬅️ Back": f"game:{key}", "☰ Menu": "menu"})
        for arg, price in reversed(prices.items()):
            data = f"pick:{key}:{kind.name}:{arg}"
            suffix = f" × {price:.2f}"
            if arg in ("HOME", "AWAY"):
                button = team_button(game.home_team if arg == "HOME" else game.guest_team, data, suffix)
            else:
                button = types.InlineKeyboardButton(text=argument(game, arg) + suffix, callback_data=data)
            keyboard.inline_keyboard.insert(0, [button])
        return await show(callback, f"{title}\n{kind.value} · Choose an outcome", keyboard, parse_mode="HTML")

    if len(selection) != 2 or selection[1] not in prices:
        return await show(callback, "This outcome is unavailable.", actions)
    arg = selection[1]
    token = token_hex(4)
    back = f"market:{key}:{kind.name}"
    prompt = (f"{title}\n{kind.value} · {escape(argument(game, arg))} × {prices[arg]:.2f}\n"
              f"Balance: {user.balance:.2f}\nChoose a stake or send a custom amount to place the bet.")
    sent = await show(callback, prompt, stake_keyboard(token, back), parse_mode="HTML")
    await state.set_data(dict(match_id=game.ID, market=kind.name, arg=arg,
                              prompt_id=sent.message_id, prompt=prompt, token=token, back=back))
    await state.set_state(Betting.stake)


async def finish_stake(message, state, data, amount):
    stake = parse_stake(amount)
    if stake is None:
        sent = await edit(message, data["prompt_id"],
                          data["prompt"] + "\nEnter a positive amount with up to two decimal places.",
                          stake_keyboard(data["token"], data["back"]))
        if sent:
            await state.update_data(prompt_id=sent.message_id)
        return
    async with get_session_factory().begin() as session:
        result = await place_bet(session, message.chat.id, data["match_id"],
                                 data["market"], data["arg"], stake)
    await state.clear()
    await edit(message, data["prompt_id"], result, actions)


@router.message(Betting.stake)
async def submit(message: types.Message, state: FSMContext):
    await finish_stake(message, state, await state.get_data(), message.text)
    await delete_input(message)


@router.callback_query(F.data.regexp(r"^stake:[a-f0-9]{8}:(50|100|200|500|1000|custom)$"))
async def preset(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    _, token, amount = callback.data.split(":", 2)
    if token != data.get("token") or callback.message.message_id != data.get("prompt_id"):
        return await callback.answer("This selection has expired.")
    if amount == "custom":
        return await callback.answer("Send your amount as a message.", show_alert=True)
    await callback.answer()
    await finish_stake(callback.message, state, data, amount)


@router.callback_query(F.data.regexp(r"^bet_my(?::[0-9]{1,7})?$"))
async def my_bets(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    page = int(callback.data.partition(":")[2] or 0)
    page_size = 10
    user_bets = Bet.user_id == callback.from_user.id
    pending = Bet.status == BetStatus.PENDING
    async with get_session_factory()() as session:
        total, upcoming = (await session.execute(
            select(func.count(), func.count().filter(pending)).select_from(Bet).where(user_bets)
        )).one()

        def pages(count):
            return (count + page_size - 1) // page_size

        upcoming_pages = pages(upcoming)
        page_count = upcoming_pages + pages(total - upcoming)
        page = min(page, max(0, page_count - 1))
        is_upcoming = page < upcoming_pages
        section_page = page if is_upcoming else page - upcoming_pages
        query = (select(Bet).join(Bet.match).where(user_bets, pending if is_upcoming else ~pending)
                 .order_by(Match.scheduled_at.desc(), Match.ID.desc(), Bet.ID)
                 .offset(section_page * page_size).limit(page_size))
        bets = list(await session.scalars(query))
    now = now_msk()
    buttons = {f"Cancel bet #{b.ID} · {b.bet_initial:.2f}": f"cancel:{b.ID}"
               for b in bets if is_upcoming and not b.match.is_ended
               and b.match.scheduled_at > now}
    if page:
        buttons["⬅️ Back"] = f"bet_my:{page - 1}"
    if page + 1 < page_count:
        buttons["➡️ Next"] = f"bet_my:{page + 1}"
    buttons.update({"☰ Menu": "menu", "🔀 Make another bet": "bet_make"})
    heading = "Upcoming" if is_upcoming else "Last"
    text = f"{heading}\n\n{format_history(bets)}" if bets else "🔜 No bets yet."
    await show(callback, text, get_keyboard(buttons), parse_mode="HTML")


@router.callback_query(F.data.regexp(r"^cancel:[0-9]{1,10}$"))
async def cancel(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    async with get_session_factory().begin() as session:
        text = await cancel_bet(session, callback.from_user.id, int(callback.data.split(":")[1]))
    await show(callback, text, actions)


@router.callback_query(F.data == "live")
async def current_games(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await show(callback, live.snapshot, get_keyboard({"🔔 Refresh": "live", "☰ Menu": "menu"}), parse_mode="HTML")
