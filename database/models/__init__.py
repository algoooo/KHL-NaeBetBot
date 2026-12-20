"""Register every mapper before SQLAlchemy resolves relationships."""

from .base import Base
from .bet import Bet, BetType
from .match import Match
from .user import User

__all__ = ["Base", "Bet", "BetType", "Match", "User"]
