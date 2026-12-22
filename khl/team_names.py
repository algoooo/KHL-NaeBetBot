from typing import TypedDict


class Team(TypedDict):
    code: str
    emoji_id: str
    colors: list[str]
    fallback: str


KHL_PACK_NAME = "KHL_teams_logos"

TEAMS: dict[str, Team] = {
    "Локомотив": {
        "code": "LOK",
        "emoji_id": "5395663016194746955",
        "colors": ["🔴", "🔵"],
        "fallback": "🔴🔵",
    },
    "Трактор": {
        "code": "TRK",
        "emoji_id": "5393322697105092230",
        "colors": ["⚫", "⚪"],
        "fallback": "⚫⚪",
    },
    "Автомобилист": {
        "code": "AVT",
        "emoji_id": "5395684942002794743",
        "colors": ["🔴", "⚪"],
        "fallback": "🔴⚪",
    },
    "Динамо М": {
        "code": "DYN",
        "emoji_id": "5395527028940221634",
        "colors": ["🔵", "⚪"],
        "fallback": "🔵⚪",
    },
    "Спартак": {
        "code": "SPR",
        "emoji_id": "5344003806688462998",
        "colors": ["🔴", "⚪"],
        "fallback": "🔴⚪",
    },
    "Торпедо": {
        "code": "TOR",
        "emoji_id": "5217698997585605245",
        "colors": ["🔵", "🔴"],
        "fallback": "🔵🔴",
    },
    "Северсталь": {
        "code": "SEV",
        "emoji_id": "5395323468965228441",
        "colors": ["⚫", "🟡"],
        "fallback": "⚫🟡",
    },
    "Салават Юлаев": {
        "code": "SAL",
        "emoji_id": "5395488546033249471",
        "colors": ["🟢", "⚪"],
        "fallback": "🟢⚪",
    },
    "СКА": {
        "code": "SKA",
        "emoji_id": "5201765394766919221",
        "colors": ["🔵", "🔴"],
        "fallback": "🔵🔴",
    },
    "Лада": {
        "code": "LAD",
        "emoji_id": "5380098106253679972",
        "colors": ["🔵", "⚪"],
        "fallback": "🔵⚪",
    },
    "Ак Барс": {
        "code": "AKB",
        "emoji_id": "5393553826475157522",
        "colors": ["🟢", "🔴"],
        "fallback": "🟢🔴",
    },
    "Сибирь": {
        "code": "SIB",
        "emoji_id": "5395406731201228147",
        "colors": ["🔵", "⚪"],
        "fallback": "🔵⚪",
    },
    "Металлург Мг": {
        "code": "MMG",
        "emoji_id": "5395475081310776746",
        "colors": ["🔵", "🔴"],
        "fallback": "🔵🔴",
    },
    "Амур": {
        "code": "AMR",
        "emoji_id": "5395435142409891775",
        "colors": ["🟠", "⚫"],
        "fallback": "🟠⚫",
    },
    "Нефтехимик": {
        "code": "NKH",
        "emoji_id": "5395605205934943631",
        "colors": ["🔵", "⚪"],
        "fallback": "🔵⚪",
    },
    "Драконы": {
        "code": "SHD",
        "emoji_id": "5249370069246451060",
        "colors": ["🔵", "🟠"],
        "fallback": "🔵🟠",
    },
    "Авангард": {
        "code": "AVG",
        "emoji_id": "5222129363725624718",
        "colors": ["⚫", "🔴"],
        "fallback": "⚫🔴",
    },
    "Барыс": {
        "code": "BAR",
        "emoji_id": "5393582083064998711",
        "colors": ["🔵", "⚪"],
        "fallback": "🔵⚪",
    },
    "Динамо Мн": {
        "code": "DMN",
        "emoji_id": "5395803564704542222",
        "colors": ["🔵", "⚪"],
        "fallback": "🔵⚪",
    },
    "ЦСКА": {
        "code": "CSK",
        "emoji_id": "5393312818680310558",
        "colors": ["🔴", "🔵"],
        "fallback": "🔴🔵",
    },
    "Адмирал": {
        "code": "ADM",
        "emoji_id": "5199525453357924611",
        "colors": ["⚫", "🔵"],
        "fallback": "⚫🔵",
    },
    "ХК Сочи": {
        "code": "SCH",
        "emoji_id": "5195069283054406874",
        "colors": ["🔵", "🟡"],
        "fallback": "🔵🟡",
    },
}


TEAMS_BY_CODE = {
    team["code"]: team
    for team in TEAMS.values()
}

TEAMS_BY_EMOJI_ID = {
    team["emoji_id"]: team
    for team in TEAMS.values()
}