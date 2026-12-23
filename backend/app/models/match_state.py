
"""Live match state database model."""

from datetime import datetime, timezone
from typing import Optional
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base


class MatchState(Base):
    """Stores the current state and simulator lease of a match."""

    __tablename__ = "match_state"

    __table_args__ = (
        CheckConstraint(
            "current_over_number >= 0",
            name="ck_match_state_over_number",
        ),
        CheckConstraint(
            "current_legal_balls_in_over BETWEEN 0 AND 5",
            name="ck_match_state_legal_balls",
        ),
    )

    match_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("matches.id"),
        primary_key=True,
    )

    current_innings_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("innings.id"),
        nullable=True,
    )

    last_seq: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
    )

    current_over_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    current_legal_balls_in_over: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    simulator_running: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    simulator_owner_id: Mapped[Optional[str]] = mapped_column(
        String,
        nullable=True,
    )

    simulator_heartbeat_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
