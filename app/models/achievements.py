"""SQLAlchemy ORM model for DinoSpeak Verified Student Achievements & Social Sharing History."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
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

_JSON_DICT_TYPE = JSON().with_variant(JSONB, "postgresql")


class StudentAchievement(Base):
    """Backend-authoritative persistent student achievement records eligible for celebration & sharing."""

    __tablename__ = "student_achievements"
    __table_args__ = (
        UniqueConstraint("student_id", "achievement_key", name="uq_student_achievement_key"),
        CheckConstraint("xp_earned >= 0", name="ck_student_ach_xp_nonneg"),
        CheckConstraint("coins_earned >= 0", name="ck_student_ach_coins_nonneg"),
        CheckConstraint("shared_count >= 0", name="ck_student_ach_shared_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    achievement_key: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    template_key: Mapped[str] = mapped_column(String(64), nullable=False)

    title_en: Mapped[str] = mapped_column(String(160), nullable=False)
    title_ta: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    subtitle_en: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    subtitle_ta: Mapped[str] = mapped_column(String(240), nullable=False, server_default="")
    description_en: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    description_ta: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    congrats_en: Mapped[str] = mapped_column(String(120), nullable=False, server_default="Congratulations!")
    congrats_ta: Mapped[str] = mapped_column(String(140), nullable=False, server_default="வாழ்த்துக்கள்!")

    source_type: Mapped[str] = mapped_column(String(48), nullable=False, server_default="system")
    source_id: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    course_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    module_key: Mapped[str | None] = mapped_column(String(48), nullable=True)
    world_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    world_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    badge_code: Mapped[str | None] = mapped_column(String(48), nullable=True)

    rank_position: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    score_correct: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    streak_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rounds_completed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rounds_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    level_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    level_title: Mapped[str | None] = mapped_column(String(100), nullable=True)

    xp_earned: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    coins_earned: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        _JSON_DICT_TYPE, nullable=False, server_default="{}", default=dict
    )

    achieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    celebrated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    shared_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_shared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
