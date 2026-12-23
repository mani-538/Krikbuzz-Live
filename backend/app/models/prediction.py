
"""Prediction database model."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base


class Prediction(Base):
    """Stores a user's prediction for a specific match over."""

    __tablename__ = "predictions"

    __table_args__ = (
        UniqueConstraint(
            "match_id",
            "user_id",
            "innings_number",
            "over_number",
            name="uq_predictions_user_over",
        ),
        CheckConstraint(
            "over_number >= 0",
            name="ck_predictions_over_number",
        ),
        CheckConstraint(
            "bucket IN ('0-5', '6-10', '11+')",
            name="ck_predictions_bucket",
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

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
    )

    innings_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    over_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    bucket: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    points_awarded: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    scored_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
