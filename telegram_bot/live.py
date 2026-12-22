"""Current games from the polling process's last successful KHL refresh."""
from datetime import datetime, timedelta

from html import escape

from database.models import Match
from telegram_bot.tools.formatting import matchup


def current_matches(games, now):
    rows = []
    for game in games:
        if game["finished"]:
            continue
        try:
            start = datetime.strptime(f"{game['date']} {game['time']}", "%Y-%m-%d %H:%M")
        except ValueError:
            continue
        if not now - timedelta(hours=6) <= start <= now:
            continue
        teams = Match(home_team=game["home"]["name"], guest_team=game["away"]["name"])
        home, away = game["home_score"], game["away_score"]
        score = f"{home}:{away}" if None not in (home, away) else "Score unavailable"
        periods = game["periods"]
        latest = next((name for name in ("overtime", "third", "second", "first")
                       if periods.get(name)), None)
        period = f"Last reported period: {latest}" if latest else "Period unavailable"
        status = game.get("live_status") or period
        rows.append(f"{matchup(teams)} · {score}\n{escape(str(status))}")
    summary = "\n\n".join(rows) or "No current matches."
    return f"🏒 Current matches · Updated {now:%H:%M %d.%m}\n\n{summary}"


snapshot = "Waiting for the first KHL update."
