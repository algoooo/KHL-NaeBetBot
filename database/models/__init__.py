"""Register every mapper before SQLAlchemy resolves relationships."""

from .base import Base
from .bet import Bet, BetStatus, BetType
from .match import Match
from .user import ProfileCooldown, User

__all__ = ["Base", "Bet", "BetStatus", "BetType", "Match", "ProfileCooldown", "User"]
