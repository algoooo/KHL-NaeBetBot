
from typing import TYPE_CHECKING

from datetime import datetime
from sqlalchemy import func, Boolean
from sqlalchemy.orm import relationship, mapped_column, Mapped
from sqlalchemy.types import String, DateTime

from database.models.base import Base


if TYPE_CHECKING:
    from database.models.bet import Bet


class Match(Base):
    __tablename__ = "match"

    ID: Mapped[int] = mapped_column(
        autoincrement=True,
        primary_key=True
    )

    khl_id: Mapped[int | None] = mapped_column(unique=True)

    home_team: Mapped[str] = mapped_column( # e.g. DMN, SEV, CSK, BAR
        String(255),
        nullable=False
    )
    guest_team: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    score: Mapped[str | None] = mapped_column( # e.g. 1:5 or 15:4
        String(5),
        nullable=True
    )

    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )


    registered_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    is_ended: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    bets: Mapped[list["Bet"]] = relationship("Bet", back_populates='match', cascade="all, delete-orphan")


    def __str__(self):
        if not self.is_ended:
            return f"{self.home_team}:{self.guest_team} ({self.scheduled_at.strftime('%H:%M %d.%m')})"
        return f"{self.home_team}:{self.guest_team} ({self.scheduled_at.strftime('%H:%M %d.%m')}) - ended with {self.score}"
