"""Run python -m telegram_bot.import_games for one calendar refresh."""
import asyncio
import logging
from datetime import datetime
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from database.init_db import initialize_tables
from database.models import Bet, BetStatus, BetType, Match, ProfileCooldown, User
from database.session import get_engine, get_session_factory
from khl.khl_parser import KHLClient
from telegram_bot.tools.formatting import matchup
from telegram_bot import live
from telegram_bot.betting import now_msk

logger = logging.getLogger(__name__)


def won(bet, score, finish_type):
    home, away = map(int, score.split(":"))
    if bet.bet_type == BetType.WINNER:
        return bet.bet_arg == ("HOME" if home > away else "AWAY")
    if bet.bet_type == BetType.TOTAL_OVER:
        return home + away > Decimal(bet.bet_arg)
    if bet.bet_type == BetType.TOTAL_UNDER:
        return home + away < Decimal(bet.bet_arg)
    if bet.bet_type == BetType.FINISH_TYPE:
        return None if not finish_type else bet.bet_arg == finish_type
    if bet.bet_type == BetType.BOTH_SCORE:
        return bet.bet_arg == ("YES" if home and away else "NO")
    if bet.bet_type == BetType.TOTAL_PARITY:
        return bet.bet_arg == ("EVEN" if (home + away) % 2 == 0 else "ODD")
    if bet.bet_type == BetType.GOAL_DIFFERENCE:
        return bet.bet_arg == ("ONE" if abs(home - away) == 1 else "TWO_OR_MORE")
    return bet.bet_arg == score


async def settle(session, results):
    payouts = []
    if not results:
        return payouts
    # Recheck pending status under a row lock so concurrent refreshes pay once.
    query = (select(Bet).where(Bet.match_id.in_(results), Bet.status == BetStatus.PENDING)
             .order_by(Bet.user_id, Bet.ID).with_for_update(of=Bet))
    for bet in await session.scalars(query):
        outcome = won(bet, *results[bet.match_id])
        if outcome is None:
            continue
        if outcome:
            user = await session.get(User, bet.user_id, with_for_update=True, populate_existing=True)
            user.balance = round(user.balance + bet.bet_on_win, 2)
            bet.status = BetStatus.WON
            payouts.append((bet.user_id, f"🎉 Bet #{bet.ID} won!\n{matchup(bet.match)} · {bet.match.score}\n"
                                         f"Credited: {bet.bet_on_win:.2f}"))
        else:
            bet.status = BetStatus.LOST
    return payouts


async def refresh(session, games):
    existing = {m.khl_id: m for m in await session.scalars(
        select(Match).where(Match.khl_id.is_not(None))
    )}
    results = {}
    new_games = {}
    now = now_msk()
    for game in games:
        key = int(game["id"])
        match = existing.get(key)
        if game["finished"]:
            if match:
                match.is_ended = True
                if game["score"]:
                    match.score = game["score"]
                    results[match.ID] = (match.score, game.get("finish_type"))
            continue
        try:
            start = datetime.strptime(f"{game['date']} {game['time']}", "%Y-%m-%d %H:%M")
        except ValueError:
            logger.warning("Missing or invalid start time for KHL game %s", key)
            continue
        home, away = game["home"]["name"], game["away"]["name"]
        if match and not match.is_ended:
            match.scheduled_at = start
            match.home_team, match.guest_team = home, away
        elif not match and start > now:
            new_games[key] = dict(khl_id=key, scheduled_at=start, home_team=home, guest_team=away)
    if new_games:
        query = insert(Match).on_conflict_do_nothing(index_elements=[Match.khl_id])
        await session.execute(query, list(new_games.values()))
    payouts = await settle(session, results)
    await session.execute(delete(ProfileCooldown).where(ProfileCooldown.expires_at <= now))
    return payouts


async def sync_games(bot):
    async with KHLClient() as client:
        games = await client.get_all_games()
    async with get_session_factory().begin() as session:
        payouts = await refresh(session, games)
    # Telegram failures must never undo a committed payout.
    for chat_id, text in payouts:
        try:
            await bot.send_message(chat_id, text, parse_mode="HTML")
        except Exception:
            logger.exception("Could not deliver payout notice to %s", chat_id)
    live.snapshot = live.current_matches(games, now_msk())
    logger.info("Checked %d KHL games", len(games))


async def watch_games(interval, bot):
    while True:
        try:
            await sync_games(bot)
        except Exception:
            logger.exception("KHL refresh failed. Retrying in %s seconds", interval)
        await asyncio.sleep(interval)


async def main():
    from telegram_bot.client import create_bot

    try:
        async with create_bot() as bot:
            await initialize_tables()
            await sync_games(bot)
    finally:
        await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
