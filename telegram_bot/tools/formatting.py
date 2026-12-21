from database.models import Bet, Match
from khl.team_names import TEAMS


def team_labels(game: Match) -> dict[str, str]:
    home, away = game.home_team, game.guest_team
    return {
        "HOME": TEAMS[home][0] if home in TEAMS else home,
        "AWAY": TEAMS[away][1] if away in TEAMS else away,
    }


def format_match(game: Match) -> str:
    teams = team_labels(game)
    result = f" - ended with {game.score}" if game.is_ended and game.score else ""
    return f"{teams['HOME']} : {teams['AWAY']} ({game.scheduled_at:%H:%M %d.%m}){result}"


def format_bet(bet: Bet) -> str:
    pick = team_labels(bet.match).get(bet.bet_arg, bet.bet_arg)
    return (
        f"Bet on match {format_match(bet.match)}\n"
        f"{bet.bet_type.value} ({pick})\n"
        f"Status: {bet.status.value}\n"
        f"Initial: {bet.bet_initial:.2f}\n"
        f"Coefficient: {bet.coefficient:.2f}\n"
        f"On win: {bet.bet_on_win:.2f}\n"
        f"Made at: {bet.registered_at:%H:%M %d.%m}"
    )
