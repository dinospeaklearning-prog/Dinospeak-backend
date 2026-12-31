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
    LargeBinary,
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
    teacher_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("teacher_accounts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    course_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    batch_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("course_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_course_batch_class: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", index=True
    )
    language: Mapped[str] = mapped_column(String(16), nullable=False, server_default="en")
    thumbnail_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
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
    live_session_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("academy_live_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    class_duration_sec: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    attendance_percent: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    attendance_status: Mapped[str] = mapped_column(String(24), nullable=False, server_default="absent")
    is_late: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    course_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    batch_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("course_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )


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
    teacher_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("teacher_accounts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # 'homework' | 'quiz'
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    board: Mapped[str] = mapped_column(String(80), nullable=False, server_default="All Boards")
    subject: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    chapter: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    topic: Mapped[str] = mapped_column(String(140), nullable=False, server_default="")
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    tamil_title: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    instructions: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    max_marks: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    points_per_question: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    time_limit_sec: Mapped[int] = mapped_column(Integer, nullable=False, server_default="30")
    xp_reward: Mapped[int] = mapped_column(Integer, nullable=False, server_default="40")
    attachment_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    questions_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, server_default="[]")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="published")  # draft | published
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


class AcademyLiveSession(Base):
    """Persistent Step 5 live classroom session (serverless-safe, zero-cost WebRTC coordinator & Step 6 foundation)."""

    __tablename__ = "academy_live_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    teacher_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("teacher_accounts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    course_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("courses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    batch_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("course_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    teacher_name: Mapped[str] = mapped_column(String(120), nullable=False, server_default="Teacher")
    teacher_peer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default="live", index=True
    )  # live | ended | cancelled
    actual_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    actual_ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_by_role: Mapped[str | None] = mapped_column(String(24), nullable=True)
    end_reason: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    camera_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    mic_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    screen_sharing_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    max_live_capacity: Mapped[int] = mapped_column(Integer, nullable=False, server_default="12")
    peak_participants_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    teacher_heartbeat_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # Step 6 forward-compatible foundations (inactive in Step 5)
    quiz_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    class_points_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    recording_status: Mapped[str] = mapped_column(String(24), nullable=False, server_default="disabled")


class AcademyLiveParticipant(Base):
    """Real-time participant roster, join/leave ledger, raise-hand & mic permission state per live session."""

    __tablename__ = "academy_live_participants"
    __table_args__ = (UniqueConstraint("session_id", "peer_id", name="uq_live_sess_peer"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_live_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    peer_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False, server_default="student")
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_online: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", index=True)
    hand_raised: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    hand_raised_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mic_permitted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_muted_by_teacher: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_removed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_heartbeat_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    total_connected_seconds: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    participation_points: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class AcademyLiveChatMessage(Base):
    """Sanitized real-time classroom chat messages scoped to a live session."""

    __tablename__ = "academy_live_chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_live_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sender_role: Mapped[str] = mapped_column(String(20), nullable=False)
    sender_user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    sender_name: Mapped[str] = mapped_column(String(120), nullable=False)
    message_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AcademyLiveSignal(Base):
    """PostgreSQL-backed WebRTC offer/answer/ICE & control signals (serverless-compatible)."""

    __tablename__ = "academy_live_signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_live_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_peer_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    to_peer_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    signal_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AcademyMediaBlob(Base):
    """Serverless-durable storage for uploaded Academy recorded videos & thumbnails."""

    __tablename__ = "academy_media_blobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False)
    content_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AcademyAttendancePolicy(Base):
    """Admin-configurable attendance calculation thresholds for Dino Academy live classes."""

    __tablename__ = "academy_attendance_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    present_min_percent: Mapped[int] = mapped_column(Integer, nullable=False, server_default="75")
    late_join_grace_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    min_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="5")
    updated_by_admin: Mapped[str] = mapped_column(String(80), nullable=False, server_default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AcademyLiveQuiz(Base):
    """Server-authoritative Live Quiz launched inside an active Live Classroom session."""

    __tablename__ = "academy_live_quizzes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    live_session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_live_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assignment_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("academy_assignments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    teacher_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("teacher_accounts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    topic: Mapped[str] = mapped_column(String(180), nullable=False, server_default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="active", index=True)  # active | completed
    current_question_index: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    question_status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="idle")  # idle | active | revealed | ended
    question_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    question_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    question_duration_sec: Mapped[int] = mapped_column(Integer, nullable=False, server_default="30")
    questions_snapshot_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, server_default="[]")
    joined_student_ids_json: Mapped[list[int]] = mapped_column(JSONB, nullable=False, server_default="[]")
    launched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AcademyLiveQuizResponse(Base):
    """Single-submission server-scored student answer to a Live Quiz question."""

    __tablename__ = "academy_live_quiz_responses"
    __table_args__ = (
        UniqueConstraint("live_quiz_id", "question_index", "student_id", name="uq_live_quiz_q_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    live_quiz_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_live_quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academy_classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_index: Mapped[int] = mapped_column(Integer, nullable=False)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    selected_index: Mapped[int] = mapped_column(Integer, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    points_earned: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    response_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
