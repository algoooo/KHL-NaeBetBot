from html import escape

from database.models import Bet, Match
from khl.team_names import TEAMS


def team_labels(game: Match) -> dict[str, str]:
    home, away = game.home_team, game.guest_team
    return {
        "HOME": TEAMS[home][0] if home in TEAMS else home,
        "AWAY": TEAMS[away][1] if away in TEAMS else away,
    }


def matchup(game: Match) -> str:
    teams = team_labels(game)
    return f"{teams['HOME']} : {teams['AWAY']}"


def argument(game, arg):
    return team_labels(game).get(arg, arg.replace("_", " ").capitalize())


def format_match(game: Match) -> str:
    result = f" - ended with {game.score}" if game.is_ended and game.score else ""
    return f"{matchup(game)} ({game.scheduled_at:%H:%M %d.%m}){result}"


def format_bet(bet: Bet) -> str:
    pick = argument(bet.match, bet.bet_arg)
    return (
        f"Bet #{bet.ID} · {format_match(bet.match)}\n"
        f"{bet.bet_type.value} ({pick})\n"
        f"Status: {bet.status.value}\n"
        f"Initial: {bet.bet_initial:.2f}\n"
        f"Coefficient: {bet.coefficient:.2f}\n"
        f"On win: {bet.bet_on_win:.2f}\n"
        f"Made at: {bet.registered_at:%H:%M %d.%m}"
    )


def format_history_bet(bet: Bet) -> str:
    header, _, details = format_bet(bet).partition("\n")
    return f"<b>{escape(header)}</b>\n{escape(details)}"
