"""PostgreSQL models for Live Quiz Mastery Stars, Daily Quiz Records & Permanent Trophy Milestones."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StudentMasteryQuizRecord(Base):
    """Idempotent Mastery Stars record per completed live quiz per participating student."""

    __tablename__ = "student_mastery_quiz_records"
    __table_args__ = (
        UniqueConstraint("student_id", "live_quiz_id", name="uq_mastery_quiz_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    live_quiz_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_live_quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    course_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    batch_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    course_name: Mapped[str] = mapped_column(String(180), nullable=False, server_default="")
    batch_name: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    quiz_title: Mapped[str] = mapped_column(String(180), nullable=False, server_default="")
    topic: Mapped[str] = mapped_column(String(180), nullable=False, server_default="")
    correct_answers: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    accuracy_percent: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    stars_earned: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    xp_earned: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    answers_snapshot_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class StudentTrophyMilestone(Base):
    """Permanent non-duplicate Trophy Milestone unlocked by cumulative Mastery Stars."""

    __tablename__ = "student_trophy_milestones"
    __table_args__ = (
        UniqueConstraint("student_id", "milestone_code", name="uq_mastery_trophy_student_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    milestone_code: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    title_en: Mapped[str] = mapped_column(String(100), nullable=False)
    title_ta: Mapped[str] = mapped_column(String(140), nullable=False, server_default="")
    threshold_stars: Mapped[int] = mapped_column(Integer, nullable=False, server_default="30")
    total_stars_at_unlock: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    course_name: Mapped[str] = mapped_column(String(180), nullable=False, server_default="")
    batch_name: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    achieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    celebrated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
