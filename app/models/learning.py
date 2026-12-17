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
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class LearningTopic(Base):
    """Grades 1-9 child-friendly learning topic with examples and practice Q&As."""

    __tablename__ = "learning_topics"
    __table_args__ = (
        CheckConstraint("class_level >= 1 AND class_level <= 9", name="grades_1_to_9"),
        CheckConstraint("topic_order > 0", name="topic_order_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_id: Mapped[int] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    material_id: Mapped[int | None] = mapped_column(
        ForeignKey("study_materials.id", ondelete="SET NULL"), nullable=True, index=True
    )
    topic_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    examples: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    practice_questions: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    source_type: Mapped[str] = mapped_column(String(20), nullable=False, default="text")
    color_theme: Mapped[str] = mapped_column(
        String(24), nullable=False, default="dino_green"
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    quiz_questions: Mapped[list["TopicQuizQuestion"]] = relationship(
        back_populates="topic",
        cascade="all, delete-orphan",
        order_by="TopicQuizQuestion.question_order",
    )


class TopicQuizQuestion(Base):
    """Interactive multiple-choice quiz question belonging to a learning topic."""

    __tablename__ = "topic_quiz_questions"
    __table_args__ = (
        CheckConstraint("question_order > 0", name="question_order_positive"),
        CheckConstraint(
            "correct_option_index >= 0 AND correct_option_index <= 3",
            name="correct_option_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("learning_topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    correct_option_index: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)

    topic: Mapped["LearningTopic"] = relationship(back_populates="quiz_questions")


class StudentQuizAttempt(Base):
    """Recorded quiz score and dino stars earned by a student for a topic."""

    __tablename__ = "student_quiz_attempts"
    __table_args__ = (
        CheckConstraint("class_level >= 1 AND class_level <= 9", name="grades_1_to_9"),
        CheckConstraint("score_percent >= 0 AND score_percent <= 100", name="score_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("learning_topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    total_questions: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    correct_answers: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    score_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    stars_earned: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
