import unittest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

import test_database
from khl.khl_parser import KHLClient
from database import crud
from database.models import BetStatus, BetType
from telegram_bot.live import current_matches
from telegram_bot.betting import cancel_bet, parse_stake, place_bet
from telegram_bot.import_games import refresh, sync_games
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
        for module in ("betting", "routes.bet", "routes.profile", "import_games"):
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
        fixture = ('<tg-emoji emoji-id="5395663016194746955">🔴</tg-emoji> LOK : '
                   'TRK <tg-emoji emoji-id="5393322697105092230">⚫</tg-emoji>')
        self.assertIn("02.01", event.message.edit_text.call_args.args[0])
        self.assertNotIn("Today", str(event.message.edit_text.call_args))
        row = event.message.edit_text.call_args.kwargs["reply_markup"].inline_keyboard[0]
        self.assertEqual([b.text for b in row], ["LOK", "vs", "TRK"])
        self.assertEqual({b.callback_data for b in row}, {f"game:{match.ID}"})
        self.assertEqual([b.icon_custom_emoji_id for b in row],
                         ["5395663016194746955", None, "5393322697105092230"])
        self.assertNotIn("MSK", event.message.edit_text.call_args.args[0])
        event.data = f"game:{match.ID}"
        await bet.choose(event, state)
        self.assertIn("Finish type", str(event.message.edit_text.call_args))
        event.data = f"market:{match.ID}:WINNER"
        await bet.choose(event, state)
        self.assertIn("LOK × 1.95", str(event.message.edit_text.call_args))
        event.data = f"pick:{match.ID}:WINNER:HOME"
        await bet.choose(event, state)
        state.get_data.return_value = state.set_data.call_args.args[0]
        event.text = "20"
        await bet.submit(event, state)
        self.assertEqual(event.delete.await_count, 2)
        self.assertIn(fixture, event.bot.edit_message_text.call_args.kwargs["text"])
        self.assertIn("Winner (LOK)", event.bot.edit_message_text.call_args.kwargs["text"])
        self.assertEqual(event.bot.edit_message_text.call_args.kwargs["message_id"],
                         state.get_data.return_value["prompt_id"])
        event.data = "bet_my"
        await bet.my_bets(event, state)
        self.assertEqual(event.message.edit_text.call_args.kwargs["parse_mode"], "HTML")
        history = event.message.edit_text.call_args.args[0]
        self.assertIn(f"<b>{fixture}", history)
        self.assertRegex(history, r"</b>\n#\d+ Win\(LOK\) · 20 → 39 \(1.95\), Pending")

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

    async def test_payout_delivery(self):
        game = dict(id=19, date="2099-01-02", time="12:30", finished=False,
                    home={"name": "Локомотив"}, away={"name": "Трактор"})
        async with self.factory.begin() as session:
            await refresh(session, [game])
            match, = await crud.list_matches(session)
            for uid, pick in [(42, "HOME"), (43, "HOME"), (44, "AWAY")]:
                await crud.create_user(session, telegram_id=uid, username=str(uid))
                await place_bet(session, uid, match.ID, "WINNER", pick, 20)

        async def send(uid, text, **kwargs):
            async with self.factory() as session:
                self.assertEqual((await crud.get_user(session, uid)).balance, 1019)
            if uid == 42:
                raise RuntimeError("blocked")

        bot = AsyncMock()
        bot.send_message.side_effect = send
        with patch("telegram_bot.import_games.KHLClient") as client:
            client.return_value.__aenter__.return_value.get_all_games.return_value = [
                dict(game, finished=True, score="2:1")]
            with self.assertLogs("telegram_bot.import_games", level="ERROR"):
                await sync_games(bot)
            await sync_games(bot)
        calls = bot.send_message.await_args_list
        self.assertEqual([call.args[0] for call in calls], [42, 43])
        self.assertIn("Credited: 39.00", calls[1].args[1])

    async def test_profile_cooldown(self):
        state = FSMContext(MemoryStorage(), StorageKey(bot_id=1, chat_id=45, user_id=45))
        event = MagicMock()
        event.from_user.id = 45
        event.from_user.username = "test"
        event.answer = AsyncMock()
        event.delete = AsyncMock()
        event.message.message_id = 123
        event.message.edit_text = AsyncMock(return_value=event.message)
        await profile.start_profile(event, state)
        await profile.confirm_deletion(event, state)
        self.assertIn("24 hours", event.message.edit_text.call_args.args[0])
        await profile.delete_profile(event, state)
        await profile.start_profile(event, state)
        self.assertIsNone(event.answer.call_args.kwargs["reply_markup"])
        self.now = datetime(2099, 1, 2, 11, 59, 59)
        await profile.start_profile(event, state)
        self.assertIn("02.01.2099 at 12:00:00", event.answer.call_args.args[0])
        async with self.factory() as session:
            self.assertIsNone(await crud.get_user(session, 45))
        self.now = datetime(2099, 1, 2, 12)
        await profile.start_profile(event, state)
        await profile.delete_profile(event, state)
        async with self.factory() as session:
            self.assertEqual((await crud.get_user(session, 45)).balance, 1000)

    async def test_history_pages(self):
        event = MagicMock()
        event.from_user.id = 45
        event.answer = AsyncMock()
        event.message.edit_text = AsyncMock()

        async def history(data):
            event.data = data
            await bet.my_bets(event, AsyncMock())
            call = event.message.edit_text.call_args
            return call.args[0], [button.callback_data for row in call.kwargs["reply_markup"].inline_keyboard
                                  for button in row if button.callback_data.startswith("bet_my")]

        async with self.factory.begin() as session:
            await crud.create_user(session, telegram_id=45, username="test")
            match = await crud.create_match(session, home_team="A", guest_team="B",
                                            scheduled_at=datetime(2099, 1, 2, 18))
            params = dict(user_id=45, match_id=match.ID, bet_initial=10, bet_on_win=20,
                          coefficient=2, bet_type=BetType.WINNER, bet_arg="HOME")
            await crud.create_bet(session, **params, status=BetStatus.WON)
        last, links = await history("bet_my")
        self.assertTrue(last.startswith("Last"))
        self.assertIn("Won", last)
        self.assertEqual(links, [])

        async with self.factory.begin() as session:
            for _ in range(11):
                await crud.create_bet(session, **params)
        first, links = await history("bet_my")
        self.assertTrue(first.startswith("Upcoming"))
        self.assertEqual(first.count("Pending"), 10)
        self.assertEqual(links, ["bet_my:1"])
        second, links = await history("bet_my:1")
        self.assertEqual(second.count("Pending"), 1)
        self.assertNotIn("Won", second)
        self.assertEqual(links, ["bet_my:0", "bet_my:2"])
        self.assertEqual(await history("bet_my:2"), (last, ["bet_my:1"]))

    async def test_match_groups(self):
        async with self.factory.begin() as session:
            await crud.create_user(session, telegram_id=45, username="test")
            late = await crud.create_match(session, home_team="Спартак", guest_team="Динамо М",
                                          scheduled_at=datetime(2099, 1, 2, 18))
            early = await crud.create_match(session, home_team="A&B", guest_team="C",
                                           scheduled_at=datetime(2099, 1, 1, 20))
            await place_bet(session, 45, late.ID, "WINNER", "AWAY", 50)
            await place_bet(session, 45, late.ID, "BOTH_SCORE", "NO", 10)
            await place_bet(session, 45, early.ID, "TOTAL_OVER", "4.5", 10)
        event = MagicMock()
        event.from_user.id = 45
        event.answer = AsyncMock()
        event.data = "bet_my"
        event.message.edit_text = AsyncMock()
        await bet.my_bets(event, AsyncMock())
        text = event.message.edit_text.call_args.args[0]
        self.assertEqual(text.count("<b>"), 2)
        self.assertIn("</tg-emoji> SPR : DYN <tg-emoji", text)
        self.assertIn("Win(DYN) · 50 → 102.5 (2.05)", text)
        self.assertLess(text.index("Both(False)"), text.index("A&amp;B"))
        self.assertIn("TO(4.5)", text)
        self.assertEqual(str(event.message.edit_text.call_args.kwargs["reply_markup"]).count("Cancel bet"), 3)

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
        self.assertIn(('<tg-emoji emoji-id="5395663016194746955">🔴</tg-emoji> LOK : '
                   'TRK <tg-emoji emoji-id="5393322697105092230">⚫</tg-emoji>') + " · 0:2", text)
        self.assertIn("second", text)
