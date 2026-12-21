from enum import Enum
from typing import TYPE_CHECKING

from datetime import datetime
from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import relationship, mapped_column, Mapped
from sqlalchemy.types import String, Float, DateTime
from sqlalchemy.types import Enum as SQLEnum

from database.models.base import Base


if TYPE_CHECKING:
    from database.models.user import User
    from database.models.match import Match

class BetType(str, Enum):
    TOTAL_OVER = "Total over"
    TOTAL_UNDER = "Total under"
    SCORE = "Score"
    WINNER = "Winner"
    FINISH_TYPE = "Finish type"
    BOTH_SCORE = "Both teams score"
    TOTAL_PARITY = "Total parity"
    GOAL_DIFFERENCE = "Goal difference"



class BetStatus(str, Enum):
    LOST = "Lost"
    PENDING = "Pending"
    WON = "Won"
    CANCELLED = "Cancelled"


class Bet(Base):
    __tablename__ = "bet"

    ID: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("user.telegram_id"), index=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("match.ID"), index=True)

    # ----------- Bet amount section --------------
    bet_initial: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    bet_on_win: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )
    coefficient: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )
    # --------------------------------

    status: Mapped[BetStatus] = mapped_column(
        SQLEnum(BetStatus, name="Bet status"),
        default=BetStatus.PENDING, server_default=BetStatus.PENDING.name
    )

    bet_type: Mapped[BetType] = mapped_column(
        SQLEnum(BetType, name="Bet type"),
        nullable=False
    )
    bet_arg: Mapped[str] = mapped_column( # e.g. 1:0 | 2.5 | DMN
        String(255),
        nullable=False
    )


    registered_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    user: Mapped["User"] = relationship(back_populates="bets", lazy="joined")
    match: Mapped["Match"] = relationship(back_populates="bets", lazy="joined")


    def __str__(self):
        return (
            f"Bet on match {self.match}\n"
            f"{self.bet_type.value} ({self.bet_arg})\n"
            f"Status: {self.status.value}\n"
            f"Initial: {self.bet_initial:.2f}\n"
            f"Coefficient: {self.coefficient:.2f}\n"
            f"On win: {self.bet_on_win:.2f}\n"
            f"Made at: {self.registered_at:%H:%M %d.%m}"
        )
