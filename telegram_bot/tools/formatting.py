from html import escape

from database.models import Bet, BetType, Match
from khl.team_names import TEAMS


def team_code(name: str) -> str:
    return TEAMS[name]["code"] if name in TEAMS else name


def team_label(name: str, *, home: bool) -> str:
    team = TEAMS.get(name)
    if not team:
        return escape(name)
    logo = f'<tg-emoji emoji-id="{team["emoji_id"]}">{team["colors"][0]}</tg-emoji>'
    code = escape(team["code"])
    return f"{logo} {code}" if home else f"{code} {logo}"


def matchup(game: Match) -> str:
    return f"{team_label(game.home_team, home=True)} : {team_label(game.guest_team, home=False)}"


def argument(game: Match, arg: str) -> str:
    if arg in ("HOME", "AWAY"):
        return team_code(game.home_team if arg == "HOME" else game.guest_team)
    return arg.replace("_", " ").capitalize()


def format_match(game: Match) -> str:
    result = f" - ended with {escape(game.score)}" if game.is_ended and game.score else ""
    return f"{matchup(game)} ({game.scheduled_at:%H:%M %d.%m}){result}"


def format_bet(bet: Bet) -> str:
    pick = argument(bet.match, bet.bet_arg)
    return (
        f"Bet #{bet.ID} · {format_match(bet.match)}\n"
        f"{bet.bet_type.value} ({escape(pick)})\n"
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
            lines.append(f"<b>{format_match(bet.match)}</b>")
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
