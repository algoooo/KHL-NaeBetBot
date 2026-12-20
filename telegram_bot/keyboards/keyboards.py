from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

profile_kb = InlineKeyboardMarkup(inline_keyboard=[
    [
        InlineKeyboardButton(text="Bet", callback_data="bet_make"),
        InlineKeyboardButton(text="My bets", callback_data="bet_my")
    ],
    [
        InlineKeyboardButton(text="Get bonus", callback_data="bonus")
    ],
    [
        InlineKeyboardButton(text="Delete profile", callback_data="profile_delete")
    ]
])

def get_keyboard(buttons: dict[str, str]) -> InlineKeyboardMarkup:
    keyboard = []
    for text, callback in buttons.items():
        keyboard.append([InlineKeyboardButton(text=text, callback_data=callback)])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)