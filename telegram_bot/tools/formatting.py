from html import escape

from database.models import Bet, BetType, Match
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


def argument(game: Match, arg: str, *, colored=False) -> str:
    if arg in ("HOME", "AWAY"):
        if colored:
            return team_labels(game)[arg]
        name = game.home_team if arg == "HOME" else game.guest_team
        return TEAMS[name][0].split()[-1] if name in TEAMS else name
    return arg.replace("_", " ").capitalize()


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


MARKET_CODES = {
    BetType.WINNER: "Win",
    BetType.TOTAL_OVER: "TO",
    BetType.TOTAL_UNDER: "TU",
    BetType.GOAL_DIFFERENCE: "Diff",
    BetType.TOTAL_PARITY: "Par",
    BetType.FINISH_TYPE: "Fin",
    BetType.BOTH_SCORE: "Both",
    BetType.SCORE: "Score",
}


def amount(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def format_history(bets: list[Bet]) -> str:
    lines = []
    previous = None
    for bet in bets:
        if bet.match_id != previous:
            if lines:
                lines.append("")
            lines.append(f"<b>{escape(format_match(bet.match))}</b>")
            previous = bet.match_id
        pick = argument(bet.match, bet.bet_arg)
        if bet.bet_type == BetType.BOTH_SCORE:
            pick = "True" if bet.bet_arg == "YES" else "False"
        lines.append(
            f"#{bet.ID} {MARKET_CODES[bet.bet_type]}({escape(pick)}) · "
            f"{amount(bet.bet_initial)} → {amount(bet.bet_on_win)} "
            f"({bet.coefficient:.2f}), {bet.status.value}"
        )
    return "\n".join(lines)
