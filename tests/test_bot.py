import unittest
from unittest.mock import AsyncMock, MagicMock

import test_database
from database import crud
from database.models import BetStatus
from telegram_bot.betting import parse_stake, place_bet
from telegram_bot.import_games import refresh
from telegram_bot.routes import bet, bonus, profile


class StakeTests(unittest.TestCase):
    def test_amounts(self):
        for text in (None, "0", "-1", "nan", "inf", "1.999", "1e2"):
            self.assertIsNone(parse_stake(text))
        self.assertEqual(parse_stake("10,50"), 10.5)


class BotTests(test_database.DatabaseCase):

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
        event.message.edit_text = AsyncMock()
        state = AsyncMock()
        await profile.start_profile(event, state)
        await bonus.bonus(event, state)
        await bonus.bonus(event, state)
        event.data = "bet_make"
        await bet.make_bet(event, state)
        fixture = "🟥🟦 LOK : TRK ⬜⬛"
        self.assertIn(fixture, str(event.message.edit_text.call_args))
        event.data = f"game:{match.ID}"
        await bet.choose(event, state)
        event.data = f"pick:{match.ID}:WINNER:HOME"
        await bet.choose(event, state)
        state.get_data.return_value = state.set_data.call_args.args[0]
        event.text = "20"
        await bet.submit(event, state)
        self.assertIn(fixture, event.answer.call_args.args[0])
        event.data = "bet_my"
        await bet.my_bets(event, state)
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
