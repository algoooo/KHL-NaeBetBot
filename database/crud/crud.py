"""Async persistence helpers. Writes flush and leave commit/rollback to the caller.

    async with get_session_factory().begin() as session:
        user = await create_user(session, telegram_id=123, username="alex")

Missing rows return None for reads and updates, False for deletes.
Deleting a user or match also deletes its bets via the ORM cascades.
"""

from datetime import datetime
from typing import TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Bet, BetStatus, BetType, Match, User

Row = TypeVar("Row", User, Match, Bet)


async def _save(session: AsyncSession, row: Row) -> Row:
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return row


async def _update(
    session: AsyncSession, model: type[Row], key: int,
    allowed: set[str], changes: dict[str, object],
) -> Row | None:
    if not changes or changes.keys() - allowed:
        raise ValueError(f"Provide one or more fields from {sorted(allowed)}")
    row = await session.get(model, key)
    if row is None:
        return None
    for field, value in changes.items():
        setattr(row, field, value)
    return await _save(session, row)


async def _delete(session: AsyncSession, model: type[Row], key: int) -> bool:
    row = await session.get(model, key)
    if row is None:
        return False
    await session.delete(row)
    await session.flush()
    return True


async def create_user(
    session: AsyncSession, *, telegram_id: int, username: str, balance: float = 1000.0,
) -> User:
    return await _save(session, User(telegram_id=telegram_id, username=username, balance=balance))


async def get_user(session: AsyncSession, telegram_id: int) -> User | None:
    return await session.get(User, telegram_id)


async def list_users(session: AsyncSession, *, offset: int = 0, limit: int = 100) -> list[User]:
    query = select(User).order_by(User.telegram_id).offset(offset).limit(limit)
    return list(await session.scalars(query))


async def update_user(session: AsyncSession, telegram_id: int, **changes: object) -> User | None:
    return await _update(session, User, telegram_id, {"username", "balance"}, changes)


async def delete_user(session: AsyncSession, telegram_id: int) -> bool:
    return await _delete(session, User, telegram_id)


async def create_match(
    session: AsyncSession, *, home_team: str, guest_team: str, scheduled_at: datetime,
    score: str | None = None, is_ended: bool = False,
) -> Match:
    return await _save(session, Match(
        home_team=home_team, guest_team=guest_team, scheduled_at=scheduled_at,
        score=score, is_ended=is_ended,
    ))


async def get_match(session: AsyncSession, match_id: int) -> Match | None:
    return await session.get(Match, match_id)


async def list_matches(
    session: AsyncSession, *, is_ended: bool | None = None, offset: int = 0, limit: int = 100,
) -> list[Match]:
    query = select(Match).order_by(Match.scheduled_at, Match.ID)
    if is_ended is not None:
        query = query.where(Match.is_ended == is_ended)
    return list(await session.scalars(query.offset(offset).limit(limit)))


async def update_match(session: AsyncSession, match_id: int, **changes: object) -> Match | None:
    fields = {"home_team", "guest_team", "scheduled_at", "score", "is_ended"}
    return await _update(session, Match, match_id, fields, changes)


async def delete_match(session: AsyncSession, match_id: int) -> bool:
    return await _delete(session, Match, match_id)


async def create_bet(
    session: AsyncSession, *, user_id: int, match_id: int, bet_initial: float,
    bet_on_win: float, coefficient: float, bet_type: BetType, bet_arg: str,
    status: BetStatus = BetStatus.PENDING,
) -> Bet:
    """Record a bet without changing the user's balance."""
    return await _save(session, Bet(
        status=BetStatus(status), user_id=user_id, match_id=match_id, bet_initial=bet_initial,
        bet_on_win=bet_on_win, coefficient=coefficient, bet_type=bet_type, bet_arg=bet_arg,
    ))


async def get_bet(session: AsyncSession, bet_id: int) -> Bet | None:
    return await session.get(Bet, bet_id)


async def list_bets(
    session: AsyncSession, *, user_id: int | None = None, match_id: int | None = None,
    status: BetStatus | None = None,
    offset: int = 0, limit: int = 100,
) -> list[Bet]:
    query = select(Bet).order_by(Bet.ID)
    if status is not None:
        query = query.where(Bet.status == BetStatus(status))
    if user_id is not None:
        query = query.where(Bet.user_id == user_id)
    if match_id is not None:
        query = query.where(Bet.match_id == match_id)
    return list(await session.scalars(query.offset(offset).limit(limit)))


async def update_bet(session: AsyncSession, bet_id: int, **changes: object) -> Bet | None:
    fields = {"bet_initial", "bet_on_win", "coefficient", "bet_type", "bet_arg", "status"}
    if "status" in changes:
        changes["status"] = BetStatus(changes["status"])
    return await _update(session, Bet, bet_id, fields, changes)


async def delete_bet(session: AsyncSession, bet_id: int) -> bool:
    return await _delete(session, Bet, bet_id)
