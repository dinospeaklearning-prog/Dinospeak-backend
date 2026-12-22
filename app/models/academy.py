"""SQLAlchemy ORM models for Dino Academy (Live/Recorded Classes, XP Unlock, Homework, Quizzes, Live WebRTC)."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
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


class AcademyClass(Base):
    """Admin-created live or recorded educational class for Dino Academy (Classes 1-12)."""

    __tablename__ = "academy_classes"
    __table_args__ = (
        CheckConstraint("class_level >= 1 AND class_level <= 12", name="acad_cls_level_range"),
        CheckConstraint("required_xp >= 0", name="acad_req_xp_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    class_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # 'live' | 'recorded'
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    board: Mapped[str] = mapped_column(String(80), nullable=False, server_default="All Boards")
    subject: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    chapter: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    topic: Mapped[str] = mapped_column(String(140), nullable=False, server_default="")
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    tamil_title: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    tamil_description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    teacher_name: Mapped[str] = mapped_column(String(120), nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False, server_default="en")
    thumbnail_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    materials_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, server_default="[]")
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="30")
    max_participants: Mapped[int] = mapped_column(Integer, nullable=False, server_default="40")
    timezone_name: Mapped[str] = mapped_column(String(64), nullable=False, server_default="Asia/Kolkata")
    cancel_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    required_xp: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    reward_xp: Mapped[int] = mapped_column(Integer, nullable=False, server_default="50")
    # status: draft | scheduled | live | ended | cancelled | archived | published
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default="draft", index=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AcademyClassEntitlement(Base):
    """Atomic entitlement unlocking an Academy class for a student via earned Available XP."""

    __tablename__ = "academy_entitlements"
    __table_args__ = (UniqueConstraint("student_id", "class_id", name="uq_acad_student_class_ent"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    xp_paid: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="active")  # active | refunded
    unlocked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AcademyXpTransaction(Base):
    """Ledger of XP spend (unlock), refund (cancelled live class), and Academy quiz/homework rewards."""

    __tablename__ = "academy_xp_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    tx_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # unlock | refund | reward
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(240), nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AcademyVideoProgress(Base):
    """Persistent video resume position & completion progress per student and recorded class."""

    __tablename__ = "academy_video_progress"
    __table_args__ = (UniqueConstraint("student_id", "class_id", name="uq_acad_student_video_prog"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    last_position_sec: Mapped[float] = mapped_column(Float, nullable=False, server_default="0")
    duration_sec: Mapped[float] = mapped_column(Float, nullable=False, server_default="0")
    progress_percent: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    first_accessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AcademyLiveAttendance(Base):
    """Real join/leave & raise-hand/mic state records for live classes."""

    __tablename__ = "academy_live_attendance"
    __table_args__ = (UniqueConstraint("student_id", "class_id", name="uq_acad_student_live_att"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hand_raised: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    mic_permitted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    attended_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    rejoin_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    connected_seconds: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class AcademyLiveDoubt(Base):
    """Moderated student-to-teacher doubts asked during live Academy classes."""

    __tablename__ = "academy_live_doubts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="pending")  # pending | approved | dismissed
    teacher_reply: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AcademyAssignment(Base):
    """Academy Homework & Quiz definitions (MCQ, True/False, Short Answer, Worksheet attachments)."""

    __tablename__ = "academy_assignments"
    __table_args__ = (CheckConstraint("class_level >= 1 AND class_level <= 12", name="acad_assign_cls_range"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    academy_class_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # 'homework' | 'quiz'
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    chapter: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    tamil_title: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    instructions: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    max_marks: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    xp_reward: Mapped[int] = mapped_column(Integer, nullable=False, server_default="40")
    attachment_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    questions_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, server_default="[]")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AcademySubmission(Base):
    """Student homework submissions and quiz evaluation results with teacher review support."""

    __tablename__ = "academy_submissions"
    __table_args__ = (UniqueConstraint("assignment_id", "student_id", name="uq_acad_assign_student"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assignment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_assignments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    answers_json: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, server_default="[]")
    text_answer: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    attachment_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    auto_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    teacher_marks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    teacher_feedback: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="submitted")  # submitted | graded
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
