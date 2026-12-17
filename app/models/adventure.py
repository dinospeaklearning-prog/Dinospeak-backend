from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AdventureRound(Base):
    """Expandable 100+ round Dino Adventure World definition & class-adaptive content."""

    __tablename__ = "adventure_rounds"
    __table_args__ = (
        CheckConstraint("round_number >= 1", name="adventure_round_num_positive"),
        CheckConstraint("world_number >= 1", name="adventure_world_num_positive"),
        CheckConstraint("min_pass_score >= 0 AND min_pass_score <= 100", name="adventure_pass_score_range"),
        CheckConstraint("xp_reward >= 0", name="adventure_xp_non_negative"),
        CheckConstraint("points_reward >= 0", name="adventure_points_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    round_number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    world_number: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    world_name: Mapped[str] = mapped_column(String(80), nullable=False)
    world_theme: Mapped[str] = mapped_column(String(40), nullable=False, default="forest")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    activity_type: Mapped[str] = mapped_column(String(48), nullable=False, default="mixed_challenge")
    min_pass_score: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    xp_reward: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    points_reward: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    difficulty_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="adaptive")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    media_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    audio_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    class_variants: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class StudentAdventureState(Base):
    """Persistent current adventure progress and mid-round resume checkpoint per student."""

    __tablename__ = "student_adventure_states"
    __table_args__ = (
        CheckConstraint("current_round >= 1", name="adventure_state_current_positive"),
        CheckConstraint("highest_completed_round >= 0", name="adventure_state_completed_non_neg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    current_round: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    highest_completed_round: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_round_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    active_round_progress: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class StudentAdventureRoundRecord(Base):
    """Permanent per-student score, star, replay, and anti-farming reward record per round."""

    __tablename__ = "student_adventure_round_records"
    __table_args__ = (
        UniqueConstraint("student_id", "round_number", name="uq_student_adventure_round"),
        CheckConstraint("best_score_percent >= 0 AND best_score_percent <= 100", name="adv_rec_best_range"),
        CheckConstraint("latest_score_percent >= 0 AND latest_score_percent <= 100", name="adv_rec_latest_range"),
        CheckConstraint("best_stars >= 0 AND best_stars <= 3", name="adv_rec_stars_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    round_number: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="in_progress")
    best_score_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latest_score_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accuracy_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempts_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    best_stars: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    points_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class StudentAdventureMilestone(Base):
    """Deduplicated milestone treasure chest claims (every 5 rounds + major world completions)."""

    __tablename__ = "student_adventure_milestones"
    __table_args__ = (
        UniqueConstraint("student_id", "milestone_round", name="uq_student_adventure_milestone"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    milestone_round: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    is_major_world_reward: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    points_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stars_awarded: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    badge_code: Mapped[str | None] = mapped_column(String(48), nullable=True)
    claimed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
