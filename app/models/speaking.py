from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SpeakingAttempt(Base):
    """Recorded pronunciation, listening, or AI conversation performance attempt."""

    __tablename__ = "speaking_attempts"
    __table_args__ = (
        CheckConstraint("class_level >= 1 AND class_level <= 12", name="class_level_range"),
        CheckConstraint("accuracy_score >= 0 AND accuracy_score <= 100", name="accuracy_range"),
        CheckConstraint("stars_earned >= 1 AND stars_earned <= 3", name="stars_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    activity_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    prompt_title: Mapped[str] = mapped_column(String(160), nullable=False)
    target_text: Mapped[str] = mapped_column(Text, nullable=False)
    spoken_text: Mapped[str] = mapped_column(Text, nullable=False)
    input_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="voice")
    accuracy_score: Mapped[int] = mapped_column(Integer, nullable=False)
    stars_earned: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    feedback: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SpeakingConversationMessage(Base):
    """Multi-turn interactive English conversation messages between student and Dino."""

    __tablename__ = "speaking_conversation_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_id: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    message_text: Mapped[str] = mapped_column(Text, nullable=False)
    correction_tip: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
