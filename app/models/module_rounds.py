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


class ModuleRound(Base):
    """Expandable learning round across all DinoSpeak modules (Rounds 1-20 mandatory, 21+ admin-published)."""

    __tablename__ = "module_rounds"
    __table_args__ = (
        UniqueConstraint(
            "module_key",
            "class_scope",
            "round_number",
            name="uq_module_rounds_key_scope_num",
        ),
        CheckConstraint("round_number >= 1", name="mod_round_num_positive"),
        CheckConstraint("class_scope >= 0 AND class_scope <= 12", name="mod_round_class_scope_range"),
        CheckConstraint("min_pass_score >= 0 AND min_pass_score <= 100", name="mod_round_pass_range"),
        CheckConstraint("xp_reward >= 0", name="mod_round_xp_non_neg"),
        CheckConstraint("coins_reward >= 0", name="mod_round_coins_non_neg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    module_key: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    class_scope: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, index=True)
    round_number: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    difficulty: Mapped[str] = mapped_column(String(24), nullable=False, default="adaptive")
    min_pass_score: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    xp_reward: Mapped[int] = mapped_column(Integer, nullable=False, default=35)
    coins_reward: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    audio_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    audio_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    class_variants: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class StudentModuleRoundRecord(Base):
    """Persistent per-student completion, stars, replay, and anti-duplicate reward record for module rounds."""

    __tablename__ = "student_module_round_records"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "module_key",
            "class_scope",
            "round_number",
            name="uq_student_module_round_rec",
        ),
        CheckConstraint("best_score_percent >= 0 AND best_score_percent <= 100", name="mod_rec_best_range"),
        CheckConstraint("latest_score_percent >= 0 AND latest_score_percent <= 100", name="mod_rec_latest_range"),
        CheckConstraint("stars_earned >= 0 AND stars_earned <= 3", name="mod_rec_stars_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module_key: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    class_scope: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    round_number: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="in_progress")
    best_score_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latest_score_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempts_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stars_earned: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    coins_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
