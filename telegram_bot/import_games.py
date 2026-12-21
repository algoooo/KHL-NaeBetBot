"""Run python -m telegram_bot.import_games to refresh the KHL schedule."""
import asyncio
from datetime import datetime

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert

from database.init_db import initialize_tables
from database.models import Match
from database.session import get_engine, get_session_factory
from khl.khl_parser import KHLClient
from telegram_bot.betting import now_msk


async def refresh(session, games):
    for game in games:
        key = int(game["id"])
        if game["finished"]:
            await session.execute(update(Match).where(Match.khl_id == key)
                                  .values(is_ended=True, score=game["score"]))
            continue
        try:
            start = datetime.fromisoformat(f"{game['date']}T{game['time']}")
        except ValueError:
            continue  # No confirmed start time.
        if start <= now_msk():
            continue
        values = dict(home_team=game["home"]["name"], guest_team=game["away"]["name"],
                      scheduled_at=start)
        query = insert(Match).values(khl_id=key, **values)
        await session.execute(query.on_conflict_do_update(index_elements=[Match.khl_id], set_=values))


async def main():
    async with KHLClient() as client:
        games = await client.get_all_games()
    try:
        await initialize_tables()
        async with get_session_factory().begin() as session:
            await refresh(session, games)
    finally:
        await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
