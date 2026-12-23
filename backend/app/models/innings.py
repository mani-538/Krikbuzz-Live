"""Innings database model."""

import uuid
from decimal import Decimal

from sqlalchemy import (
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base


class Innings(Base):
    """Represents one team's innings in a match."""

    __tablename__ = "innings"

    __table_args__ = (
        UniqueConstraint(
            "match_id",
            "innings_number",
            name="uq_innings_match_number",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    match_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("matches.id"),
        nullable=False,
    )

    innings_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    batting_team: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    bowling_team: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    total_runs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    wickets: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    legal_balls: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    overs_display: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default="0.0",
    )

    run_rate: Mapped[Decimal] = mapped_column(
        Numeric,
        nullable=False,
        default=Decimal("0.00"),
    )

    status: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )