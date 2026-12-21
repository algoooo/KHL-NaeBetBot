import unittest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

import test_database
from khl.khl_parser import KHLClient
from database import crud
from database.models import BetStatus
from telegram_bot.live import current_matches
from telegram_bot.betting import cancel_bet, parse_stake, place_bet
from telegram_bot.import_games import refresh
from telegram_bot.routes import bet, bonus, profile


class StakeTests(unittest.TestCase):
    def test_amounts(self):
        for text in (None, "0", "-1", "nan", "inf", "1.999", "1e2"):
            self.assertIsNone(parse_stake(text))
        self.assertEqual(parse_stake("10,50"), 10.5)


class BotTests(test_database.DatabaseCase):

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.now = datetime(2099, 1, 1, 12)
        for module in ("betting", "routes.bet", "import_games"):
            self.enterContext(patch(f"telegram_bot.{module}.now_msk", side_effect=lambda: self.now))

    async def test_flow(self):
        game = dict(id=19, date="2099-01-02", time="12:30", finished=False,
                    home={"name": "Локомотив"}, away={"name": "Трактор"})
        async with self.factory.begin() as session:
            await refresh(session, [game, game])
            match, = await crud.list_matches(session)

        event = MagicMock()
        event.from_user.id = 42
        event.from_user.username = "test"
        event.answer = AsyncMock()
        event.chat.id = event.message.chat.id = 42
        event.message.edit_text = AsyncMock()
        event.bot.edit_message_text = AsyncMock()
        event.delete = AsyncMock()
        state = AsyncMock()
        await profile.start_profile(event, state)
        event.delete.assert_awaited_once()
        await bonus.bonus(event, state)
        self.assertIn("\n\nYou:", event.message.edit_text.call_args.args[0])
        await bonus.bonus(event, state)
        self.assertIn("\n\nYou:", event.message.edit_text.call_args.args[0])
        event.data = "bet_make"
        await bet.make_bet(event, state)
        fixture = "🟥🟦 LOK : TRK ⬜⬛"
        self.assertIn("02.01", event.message.edit_text.call_args.args[0])
        self.assertNotIn("Today", str(event.message.edit_text.call_args))
        self.assertIn(fixture, str(event.message.edit_text.call_args))
        self.assertNotIn("MSK", event.message.edit_text.call_args.args[0])
        event.data = f"game:{match.ID}"
        await bet.choose(event, state)
        self.assertIn("Finish type", str(event.message.edit_text.call_args))
        event.data = f"market:{match.ID}:WINNER"
        await bet.choose(event, state)
        self.assertIn("1.95", str(event.message.edit_text.call_args))
        event.data = f"pick:{match.ID}:WINNER:HOME"
        await bet.choose(event, state)
        state.get_data.return_value = state.set_data.call_args.args[0]
        event.text = "20"
        await bet.submit(event, state)
        self.assertEqual(event.delete.await_count, 2)
        self.assertIn(fixture, event.bot.edit_message_text.call_args.kwargs["text"])
        self.assertEqual(event.bot.edit_message_text.call_args.kwargs["message_id"],
                         state.get_data.return_value["prompt_id"])
        event.data = "bet_my"
        await bet.my_bets(event, state)
        self.assertEqual(event.message.edit_text.call_args.kwargs["parse_mode"], "HTML")
        self.assertRegex(event.message.edit_text.call_args.args[0], r"^<b>Bet #.+</b>\nWinner")
        self.assertIn("Winner (🟥🟦 LOK)", event.message.edit_text.call_args.args[0])

        async with self.factory.begin() as session:
            self.assertIn("Invalid", await place_bet(session, 42, match.ID, "WINNER", "HOME", 2000))
            await refresh(session, [dict(game, finished=True, score="2:1")])
            self.assertIn("closed", await place_bet(session, 42, match.ID, "WINNER", "HOME", 10))
            await refresh(session, [dict(game, finished=True, score="2:1")])
            self.assertEqual((await crud.get_user(session, 42)).balance, 1119)
            saved, = await crud.list_bets(session)
            self.assertEqual(saved.bet_on_win, 39)
            self.assertEqual(saved.match.home_team, "Локомотив")
            self.assertEqual(saved.match.guest_team, "Трактор")
            self.assertEqual(saved.bet_arg, "HOME")
            self.assertEqual(saved.status, BetStatus.WON)

    async def test_reschedule_and_totals(self):
        game = dict(id=30, date="2099-01-02", time="12:30", finished=False,
                    home={"name": "Home"}, away={"name": "Away"})
        async with self.factory.begin() as session:
            await refresh(session, [game])
            await refresh(session, [dict(game, time="15:30")])
            match, = await crud.list_matches(session)
            self.assertEqual(match.scheduled_at.hour, 15)
            await crud.create_user(session, telegram_id=45, username="test")
            for market in ("TOTAL_OVER", "TOTAL_UNDER"):
                await place_bet(session, 45, match.ID, market, "3.5", parse_stake("10"))
            await refresh(session, [dict(game, finished=True, score=None)])
            self.assertTrue(match.is_ended)
            self.assertEqual((await crud.get_user(session, 45)).balance, 980)
            await refresh(session, [dict(game, finished=True, score="1:4")])
            self.assertEqual((await crud.get_user(session, 45)).balance, 993.5)
            self.assertEqual([b.status for b in await crud.list_bets(session)],
                             [BetStatus.WON, BetStatus.LOST])

    async def test_available_days(self):
        event = MagicMock()
        event.answer = AsyncMock()
        event.message.edit_text = AsyncMock()
        event.data = "bet_make"
        state = AsyncMock()
        async with self.factory.begin() as session:
            for day in (1, 2, 3):
                await crud.create_match(session, home_team="A", guest_team="B",
                                        scheduled_at=datetime(2099, 1, day, 15))
        await bet.make_bet(event, state)
        self.assertIn("01.01", event.message.edit_text.call_args.args[0])
        self.assertIn("Tomorrow", str(event.message.edit_text.call_args))
        event.data = "bet_make:1"
        await bet.make_bet(event, state)
        self.assertIn("02.01", event.message.edit_text.call_args.args[0])
        self.assertIn("Today", str(event.message.edit_text.call_args))
        self.now = datetime(2099, 1, 1, 15)
        event.data = "bet_make"
        await bet.make_bet(event, state)
        self.assertIn("02.01", event.message.edit_text.call_args.args[0])
        self.assertNotIn("Today", str(event.message.edit_text.call_args))
        self.now = datetime(2099, 1, 4)
        await bet.make_bet(event, state)
        self.assertIn("No upcoming matches", event.message.edit_text.call_args.args[0])

    async def test_preset_replay(self):
        async with self.factory.begin() as session:
            await crud.create_user(session, telegram_id=45, username="test")
            match = await crud.create_match(session, home_team="A", guest_team="B",
                                            scheduled_at=datetime(2099, 1, 1, 15))
        state = FSMContext(MemoryStorage(), StorageKey(bot_id=1, chat_id=45, user_id=45))
        event = MagicMock()
        event.from_user.id = event.message.chat.id = 45
        event.message.message_id = 20
        event.answer = AsyncMock()
        event.message.edit_text = AsyncMock(return_value=event.message)
        event.message.bot.edit_message_text = AsyncMock()
        event.data = f"market:{match.ID}:GOAL_DIFFERENCE"
        await bet.choose(event, state)
        choices = event.message.edit_text.call_args.kwargs["reply_markup"].inline_keyboard
        event.data = next(row[0].callback_data for row in choices if "Two or more" in row[0].text)
        await bet.router.callback_query.trigger(event, state=state)
        self.assertEqual((await state.get_data())["arg"], "TWO_OR_MORE")
        keyboard = event.message.edit_text.call_args.kwargs["reply_markup"]
        event.data = keyboard.inline_keyboard[0][0].callback_data
        await bet.preset(event, state)
        await bet.preset(event, state)
        event.answer.assert_awaited_with("This selection has expired.")
        async with self.factory() as session:
            saved, = await crud.list_bets(session)
            self.assertEqual(saved.bet_initial, 50)
            self.assertEqual(saved.user.balance, 950)

    async def test_cancel_and_cutoffs(self):
        async with self.factory.begin() as session:
            await crud.create_user(session, telegram_id=45, username="test")
            match = await crud.create_match(session, home_team="A", guest_team="B",
                                            scheduled_at=datetime(2099, 1, 3))
            self.assertIn("closed", await place_bet(session, 45, match.ID, "WINNER", "AWAY", 50))
            self.now = datetime(2099, 1, 2)
            for _ in range(2):
                await place_bet(session, 45, match.ID, "WINNER", "AWAY", 50)
            first, second = await crud.list_bets(session)
            await cancel_bet(session, 46, first.ID)
            self.assertEqual(first.status, BetStatus.PENDING)
            await cancel_bet(session, 45, first.ID)
            await cancel_bet(session, 45, first.ID)
            self.assertIsNone(await crud.get_bet(session, first.ID))
            self.now = match.scheduled_at
            await cancel_bet(session, 45, second.ID)
            self.assertEqual(second.status, BetStatus.PENDING)
            self.assertEqual((await crud.get_user(session, 45)).balance, 950)

    async def test_new_markets(self):
        game = dict(id=14, date="2099-01-01", time="12:30", finished=False,
                    home={"name": "A"}, away={"name": "B"})
        async with self.factory.begin() as session:
            await refresh(session, [game])
            match, = await crud.list_matches(session)
            await crud.create_user(session, telegram_id=45, username="test")
            for market, arg in [("FINISH_TYPE", "OVERTIME"), ("BOTH_SCORE", "YES"),
                                ("TOTAL_PARITY", "EVEN"), ("GOAL_DIFFERENCE", "ONE")]:
                await place_bet(session, 45, match.ID, market, arg, 10)
            final = dict(game, finished=True, score="3:2")
            await refresh(session, [final])
            self.assertEqual((await crud.list_bets(session))[0].status, BetStatus.PENDING)
            await refresh(session, [dict(final, finish_type="OVERTIME")])
            self.assertEqual([b.status for b in await crud.list_bets(session)],
                             [BetStatus.WON, BetStatus.WON, BetStatus.LOST, BetStatus.WON])
            self.assertEqual((await crud.get_user(session, 45)).balance, 1077.1)


class LiveTests(unittest.TestCase):
    def test_nested_online_score(self):
        raw = dict(id=1, tnId=1436, teama=1, teamb=2, date="2099-01-01", time_format="19:10",
                   isOnline=True, online={"status": "3-й период", "homeScore": 5, "visitorScore": 0,
                                         "scP": {"1": "3:0", "2": "2:0", "3": "0:0"}})
        teams = {"1": {"NAME": "A"}, "2": {"NAME": "B"}}
        game = KHLClient().parse_game(raw, teams)
        self.assertIsNone(game["score"])
        self.assertEqual(game["periods"]["third"], "0:0")
        self.assertIn("5:0\n3-й период", current_matches([game], datetime(2099, 1, 1, 21)))
        final = KHLClient().parse_game(dict(raw, approved=1, homeScore=6, visitorScore=1), teams)
        self.assertEqual(final["score"], "6:1")


    def test_latest_period(self):
        game = dict(date="2099-01-01", time="19:30", finished=False,
                    home={"name": "Локомотив"}, away={"name": "Трактор"},
                    home_score=0, away_score=2, periods={"first": "0:1", "second": "0:1"})
        text = current_matches([game], datetime(2099, 1, 1, 20, 15))
        self.assertIn("🟥🟦 LOK : TRK ⬜⬛ · 0:2", text)
        self.assertIn("second", text)
