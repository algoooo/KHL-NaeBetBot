from typing import TYPE_CHECKING

from datetime import date, datetime
from sqlalchemy import func
from sqlalchemy.orm import relationship, mapped_column, Mapped
from sqlalchemy.types import BigInteger, String, Float, DateTime

from database.models.base import Base

if TYPE_CHECKING:
    from database.models.bet import Bet


class User(Base):
    __tablename__ = "user"

    telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        autoincrement=False,
        primary_key=True
    )
    username: Mapped[str] = mapped_column(
        String(255)
    )

    balance: Mapped[float] = mapped_column(Float, default=1000.00)
    last_bonus: Mapped[date | None]

    registered_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    bets: Mapped[list["Bet"]] = relationship("Bet", back_populates='user', cascade="all, delete-orphan")


    def __str__(self):
        return (f"You: @{self.username} ({self.telegram_id}), \n"
                f"Balance: {self.balance} \n")


class ProfileCooldown(Base):
    """Keep the re-registration deadline independent of the deleted profile."""
    __tablename__ = "profile_cooldown"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
