import asyncio
import aiohttp
import json
import re

from datetime import datetime, date
from zoneinfo import ZoneInfo


class KHLClient:
    BASE_URL = "https://www.khl.ru"
    TIMEZONE = ZoneInfo("Europe/Moscow")

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64; rv:156.0) "
            "Gecko/20100101 Firefox/156.0"
        ),
        "Accept": "*/*",
        "Accept-Language": "ru-RU,ru;q=0.9",
    }

    FINISH_TYPES = {
        "": "REGULAR",
        "OT": "OVERTIME",
        "SO": "SHOOTOUT"
    }

    def __init__(self):
        self.session = None
        self.sessid = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            headers=self.HEADERS,
            trust_env=False,  # Keep KHL requests independent of Telegram and environment proxies.
            timeout=aiohttp.ClientTimeout(total=30)
        )

        try:
            await self.refresh_session()
        except Exception:
            await self.session.close()
            raise

        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.close()

    async def refresh_session(self):
        """Получение cookies и sessid."""

        async with self.session.get(self.BASE_URL) as response:
            response.raise_for_status()
            html = await response.text()

        match = re.search(
            r"""["']?bitrix_sessid["']?\s*:\s*["']([a-f0-9]{32})["']""",
            html
        )

        if not match:
            raise RuntimeError("KHL sessid not found")

        self.sessid = match.group(1)

    async def fetch_calendar(self) -> dict:
        """Получение актуального календаря КХЛ."""

        async with self.session.post(
            f"{self.BASE_URL}/rest/calendar/list/",
            data={
                "sessid": self.sessid
            },
            headers={
                "X-Requested-With": "XMLHttpRequest",
                "Referer": self.BASE_URL + "/",
                "Origin": self.BASE_URL
            }
        ) as response:

            response.raise_for_status()

            result = await response.json(content_type=None)

        if result.get("status") != "success":
            raise RuntimeError(f"KHL API error: {result}")

        return result["data"]

    def parse_game(self, game: dict, teams: dict) -> dict:
        """Преобразование матча в удобный формат."""

        finished = game.get("approved") == 1

        home_id = game["teama"]
        away_id = game["teamb"]

        # Live updates are nested. Only top-level approved results may settle bets.
        online = {} if finished else (game.get("online") or {})
        periods = online.get("scP") or {}
        home_score = online.get("homeScore", game.get("homeScore"))
        away_score = online.get("visitorScore", game.get("visitorScore"))

        home_score = (
            int(home_score)
            if home_score not in (None, "")
            else None
        )

        away_score = (
            int(away_score)
            if away_score not in (None, "")
            else None
        )

        winner = None
        winner_id = None
        total = None
        score = None
        finish_type = None

        if (
            finished
            and home_score is not None
            and away_score is not None
        ):
            total = home_score + away_score
            score = f"{home_score}:{away_score}"

            if home_score > away_score:
                winner = "HOME"
                winner_id = home_id

            elif away_score > home_score:
                winner = "AWAY"
                winner_id = away_id

            finish_type = self.FINISH_TYPES.get(
                game.get("ots", "")
            )

        return {
            "id": game["id"],
            "tournament_id": game["tnId"],
            "date": game["date"],
            "time": game["time_format"],

            "home": {
                "id": home_id,
                "name": teams[str(home_id)]["NAME"]
            },

            "away": {
                "id": away_id,
                "name": teams[str(away_id)]["NAME"]
            },

            "finished": finished,
            "live_status": online.get("status"),

            "home_score": home_score,
            "away_score": away_score,
            "score": score,
            "total": total,

            "winner": winner,
            "winner_id": winner_id,
            "finish_type": finish_type,

            "periods": {
                "first": periods.get("1") or game.get("scP1") or None,
                "second": periods.get("2") or game.get("scP2") or None,
                "third": periods.get("3") or game.get("scP3") or None,
                "overtime": periods.get("4") or game.get("scP4") or None
            }
        }

    def parse_calendar(self, data: dict) -> list[dict]:
        """Преобразование всех матчей календаря."""

        teams = data["TEAMS"]

        return [
            self.parse_game(game, teams)
            for week in data["GAMES"]
            for games in week.values()
            if isinstance(games, list)
            for game in games
        ]

    async def get_all_games(self) -> list[dict]:
        """Получение всех матчей доступного сезона."""

        data = await self.fetch_calendar()

        return self.parse_calendar(data)

    async def get_games_by_date(
        self,
        target_date: date | str
    ) -> list[dict]:
        """Получение матчей за определенную дату."""

        if isinstance(target_date, date):
            target_date = target_date.isoformat()

        data = await self.fetch_calendar()
        teams = data["TEAMS"]

        return [
            self.parse_game(game, teams)
            for week in data["GAMES"]
            for game in (week.get(target_date) or [])
        ]

    async def get_today_games(self) -> list[dict]:
        """Получение сегодняшних матчей."""

        today = datetime.now(self.TIMEZONE).date()

        return await self.get_games_by_date(today)

    async def get_finished_games(
        self,
        target_date: date | str | None = None
    ) -> list[dict]:
        """Получение завершенных матчей за день."""

        if target_date is None:
            target_date = datetime.now(self.TIMEZONE).date()

        games = await self.get_games_by_date(target_date)

        return [
            game for game in games
            if game["finished"]
        ]

    async def get_game(self, game_id: int) -> dict | None:
        """Получение конкретного матча по ID."""

        games = await self.get_all_games()

        return next(
            (game for game in games if game["id"] == game_id),
            None
        )


async def main():
    async with KHLClient() as khl:

        games = await khl.get_today_games()

        print(
            json.dumps(
                games,
                indent=4,
                ensure_ascii=False
            )
        )


if __name__ == "__main__":
    asyncio.run(main())