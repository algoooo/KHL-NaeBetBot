from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

profile_kb = InlineKeyboardMarkup(inline_keyboard=[
    [
        InlineKeyboardButton(text="🤑 Bet", callback_data="bet_make"),
        InlineKeyboardButton(text="👉 My bets", callback_data="bet_my")
    ],
    [
        InlineKeyboardButton(text="🏒 Current matches", callback_data="live"),
        InlineKeyboardButton(text="🎁 Get bonus", callback_data="bonus")
    ],
    [
        InlineKeyboardButton(text="🗑️ Delete profile", callback_data="profile_delete")
    ]
])


def get_keyboard(buttons: dict[str, str]) -> InlineKeyboardMarkup:
    keyboard = []
    for text, callback in buttons.items():
        keyboard.append([InlineKeyboardButton(text=text, callback_data=callback)])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def stake_keyboard(token: str, back: str):
    rows = []
    for group in ((50, 100, 200), (500, 1000)):
        rows.append([InlineKeyboardButton(text=str(n), callback_data=f"stake:{token}:{n}")
                     for n in group])
    rows[-1].append(InlineKeyboardButton(text="Custom", callback_data=f"stake:{token}:custom"))
    rows.append([InlineKeyboardButton(text="⬅️ Back", callback_data=back),
                 InlineKeyboardButton(text="☰ Menu", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
