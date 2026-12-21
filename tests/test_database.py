import os
import unittest
from datetime import datetime
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateSchema, DropSchema

from database import crud
from database.init_db import initialize_tables
from database.models import BetStatus, BetType
from database.session import get_engine, get_session_factory


@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL to run PostgreSQL tests")
class DatabaseCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        get_session_factory.cache_clear()
        get_engine.cache_clear()
        self.addCleanup(get_engine.cache_clear)
        self.addCleanup(get_session_factory.cache_clear)
        with patch.dict(os.environ, DATABASE_URL=os.environ["TEST_DATABASE_URL"]):
            engine = get_engine()
            self.factory = get_session_factory()
        self.addAsyncCleanup(engine.dispose)
        schema = "test_" + uuid4().hex
        engine.update_execution_options(schema_translate_map={None: schema})
        async with engine.begin() as conn:
            await conn.execute(CreateSchema(schema))

        async def cleanup():
            async with engine.begin() as conn:
                await conn.execute(DropSchema(schema, cascade=True))

        self.addAsyncCleanup(cleanup)
        await initialize_tables(engine)
        await initialize_tables(engine)

class DatabaseTests(DatabaseCase):
    async def test_crud(self):
        uid = 2**35
        async with self.factory.begin() as session:
            user = await crud.create_user(session, telegram_id=uid, username="alex")
            self.assertEqual(user.balance, 1000)
            self.assertIsNotNone(user.updated_at)
            match = await crud.create_match(
                session, home_team="DMN", guest_team="SEV", scheduled_at=datetime(2026, 1, 1)
            )
            mid = match.ID
            bets = [await crud.create_bet(
                session, user_id=uid, match_id=mid, bet_initial=10, bet_on_win=20,
                coefficient=2, bet_type=BetType.WINNER, bet_arg=team,
                **({"status": BetStatus.LOST} if team == "SEV" else {}),
            ) for team in ("DMN", "SEV")]

        async with self.factory.begin() as session:
            self.assertEqual(await crud.list_users(session), [await crud.get_user(session, uid)])
            self.assertEqual(await crud.list_matches(session, is_ended=False),
                             [await crud.get_match(session, mid)])
            bet = await crud.get_bet(session, bets[0].ID)
            self.assertIn("DMN", str(bet))
            self.assertEqual(bet.status, BetStatus.PENDING)
            self.assertIn("Status: Pending", str(bet))
            lost = await crud.list_bets(session, user_id=uid, match_id=mid, status=BetStatus.LOST)
            self.assertEqual([row.ID for row in lost], [bets[1].ID])
            with self.assertRaises(ValueError):
                await crud.update_bet(session, bet.ID, status="invalid")
            self.assertEqual(await crud.list_bets(session, user_id=uid, match_id=mid, limit=1), [bet])
            self.assertEqual(await crud.list_bets(session, user_id=1), [])
            await crud.update_user(session, uid, balance=990)
            await crud.update_match(session, mid, score="2:1", is_ended=True)
            await crud.update_bet(session, bet.ID, bet_arg="SEV", status=BetStatus.WON)
            self.assertTrue(await crud.delete_bet(session, bets[1].ID))
            with self.assertRaises(ValueError):
                await crud.update_bet(session, bet.ID, user_id=1)

        async with self.factory.begin() as session:
            bet = await crud.get_bet(session, bets[0].ID)
            self.assertEqual(bet.status, BetStatus.WON)
            self.assertEqual((bet.user.balance, bet.match.score, bet.bet_arg), (990, "2:1", "SEV"))
            self.assertFalse(await crud.delete_bet(session, bets[1].ID))
            self.assertTrue(await crud.delete_match(session, mid))
            self.assertEqual(await crud.list_bets(session), [])
            self.assertTrue(await crud.delete_user(session, uid))
            self.assertIsNone(await crud.update_user(session, uid, balance=0))

    async def test_foreign_key_failure_rolls_back_user(self):
        with self.assertRaises(IntegrityError):
            async with self.factory.begin() as session:
                await crud.create_user(session, telegram_id=1, username="alex")
                await crud.create_bet(
                    session, user_id=1, match_id=999, bet_initial=10, bet_on_win=20,
                    coefficient=2, bet_type=BetType.WINNER, bet_arg="DMN",
                )
        async with self.factory() as session:
            self.assertIsNone(await crud.get_user(session, 1))
