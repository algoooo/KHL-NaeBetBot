import json
import re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from sqlalchemy import select

from database import crud
from database.models import Bet, BetStatus, BetType, Match, User
from khl.khl_parser import KHLClient
from telegram_bot.tools.formatting import format_bet

with (Path(__file__).resolve().parents[1] / "coeffs/coeffs.json").open() as source:
    prices = json.load(source)
ODDS = {kind: prices[kind.name] for kind in BetType if kind.name in prices}


def now_msk():
    # Match.scheduled_at stores Moscow wall time without a timezone.
    return datetime.now(KHLClient.TIMEZONE).replace(tzinfo=None)


def betting_open(match, now):
    return (match is not None and not match.is_ended and match.scheduled_at > now
            and match.scheduled_at.date() <= now.date() + timedelta(days=1))


async def cancel_bet(session, user_id, bet_id):
    # Lock in the same order as settlement, and check ownership before refunding.
    query = (select(Bet).where(Bet.ID == bet_id, Bet.user_id == user_id,
                               Bet.status == BetStatus.PENDING)
             .with_for_update(of=(Match, Bet)))
    bet = await session.scalar(query.join(Bet.match))
    if not bet or bet.match.is_ended or bet.match.scheduled_at <= now_msk():
        return "This bet can no longer be cancelled."
    user = await session.get(User, user_id, with_for_update=True, populate_existing=True)
    bet.status = BetStatus.CANCELLED
    user.balance = round(user.balance + bet.bet_initial, 2)
    return f"Bet #{bet.ID} cancelled. Refunded {bet.bet_initial:.2f}. Balance: {user.balance:.2f}"


def parse_stake(text):
    value = (text or "").strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", value):
        return None
    return Decimal(value) or None


async def place_bet(session, user_id, match_id, market, arg, stake):
    kind = BetType[market]
    price = ODDS[kind][arg]
    match = await session.get(Match, match_id, with_for_update=True)
    if not betting_open(match, now_msk()):
        return "Betting is closed for this match."
    user = await session.get(User, user_id, with_for_update=True)
    if user is None:
        return "Use /start to create a profile."
    balance = Decimal(str(user.balance))
    if stake <= 0 or stake > balance:
        return f"Invalid stake. Balance: {balance:.2f}"
    payout = (stake * Decimal(str(price))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    user.balance = float(balance - stake)
    bet = await crud.create_bet(
        session, user_id=user_id, match_id=match_id, bet_type=kind, bet_arg=arg,
        bet_initial=float(stake), coefficient=price, bet_on_win=float(payout),
    )
    return f"Bet placed!\n{format_bet(bet)}\nBalance: {user.balance:.2f}"
