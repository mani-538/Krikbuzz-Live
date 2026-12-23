
"""Ball delivery database model."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..db.base import Base


class Ball(Base):
    """Represents one delivery attempt in a cricket innings."""

    __tablename__ = "balls"

    __table_args__ = (
        UniqueConstraint(
            "match_id",
            "seq",
            name="uq_balls_match_seq",
        ),
        UniqueConstraint(
            "innings_id",
            "over_number",
            "delivery_number",
            name="uq_balls_delivery_position",
        ),
        CheckConstraint(
            "over_number >= 0",
            name="ck_balls_over_number",
        ),
        CheckConstraint(
            "delivery_number >= 1",
            name="ck_balls_delivery_number",
        ),
        CheckConstraint(
            """
            is_legal IS NOT NULL AND (
                (
                    is_legal = true
                    AND legal_ball_number IS NOT NULL
                    AND legal_ball_number BETWEEN 1 AND 6
                    AND wide_runs = 0
                    AND no_ball_runs = 0
                )
                OR
                (
                    is_legal = false
                    AND legal_ball_number IS NULL
                    AND (
                        (wide_runs > 0 AND no_ball_runs = 0)
                        OR
                        (no_ball_runs > 0 AND wide_runs = 0)
                    )
                )
            )
            """,
            name="ck_balls_delivery_legality",
        ),
        CheckConstraint(
            """
            total_runs = (
                batter_runs
                + wide_runs
                + no_ball_runs
                + bye_runs
                + leg_bye_runs
                + penalty_runs
            )
            """,
            name="ck_balls_total_runs",
        ),
        CheckConstraint(
            "bowler_conceded_runs = batter_runs + wide_runs + no_ball_runs",
            name="ck_balls_bowler_conceded_runs",
        ),
        CheckConstraint(
            """
            batter_runs >= 0
            AND wide_runs >= 0
            AND no_ball_runs >= 0
            AND bye_runs >= 0
            AND leg_bye_runs >= 0
            AND penalty_runs >= 0
            AND total_runs >= 0
            AND bowler_conceded_runs >= 0
            """,
            name="ck_balls_nonnegative_runs",
        ),
        CheckConstraint(
            "NOT (wide_runs > 0 AND no_ball_runs > 0)",
            name="ck_balls_no_wide_and_no_ball",
        ),
        CheckConstraint(
            "NOT (bye_runs > 0 AND leg_bye_runs > 0)",
            name="ck_balls_no_bye_and_leg_bye",
        ),
        Index(
            "uq_balls_legal_position",
            "innings_id",
            "over_number",
            "legal_ball_number",
            unique=True,
            postgresql_where=text("legal_ball_number IS NOT NULL"),
        ),
        Index(
            "ix_balls_match_innings_over",
            "match_id",
            "innings_id",
            "over_number",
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

    innings_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("innings.id"),
        nullable=False,
    )

    seq: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    over_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    delivery_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    legal_ball_number: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    batter_name: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    bowler_name: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    batter_runs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    wide_runs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    no_ball_runs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    bye_runs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    leg_bye_runs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    penalty_runs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    total_runs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    bowler_conceded_runs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    is_legal: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    is_wicket: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    wicket_type: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    dismissed_batter: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
