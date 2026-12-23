"""Pydantic schemas for Dino Academy (Live/Recorded Classes, Schedule, XP Unlock, Homework, Quizzes)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AcademyMaterialItem(BaseModel):
    title: str
    file_url: str
    file_type: str = "pdf"
    size_label: str = ""


class AcademyQuizQuestion(BaseModel):
    question_order: int = 1
    question_type: str = Field(default="mcq", pattern="^(mcq|true_false|short_answer)$")
    question_en: str
    question_ta: str = ""
    options_en: list[str] = Field(default_factory=list)
    options_ta: list[str] = Field(default_factory=list)
    correct_index: int | None = None
    expected_answer: str = ""
    marks: int = 1
    explanation_en: str = ""


class AcademyClassOut(BaseModel):
    id: int
    code: str
    class_type: str
    class_level: int
    board: str
    subject: str
    chapter: str
    topic: str
    title: str
    tamil_title: str
    description: str
    tamil_description: str
    teacher_name: str
    language: str
    thumbnail_url: str | None = None
    materials_json: list[dict[str, Any]] = Field(default_factory=list)
    scheduled_at: datetime | None = None
    duration_minutes: int
    required_xp: int
    reward_xp: int
    status: str
    is_published: bool
    teacher_photo_url: str | None = None
    scheduled_date_ist: str = ""
    start_time_ist: str = ""
    end_time_ist: str = ""
    max_participants: int = 40
    actual_started_at: datetime | None = None
    actual_ended_at: datetime | None = None
    # Student-contextual fields
    is_unlocked: bool = False
    xp_paid: int = 0
    watch_position_sec: float = 0.0
    watch_duration_sec: float = 0.0
    watch_progress_percent: int = 0
    watch_completed: bool = False
    attended: bool = False
    live_participants_count: int = 0


class AcademyAssignmentOut(BaseModel):
    id: int
    academy_class_id: int | None = None
    kind: str  # homework | quiz
    class_level: int
    subject: str
    chapter: str
    title: str
    tamil_title: str
    instructions: str
    due_date: datetime | None = None
    max_marks: int
    xp_reward: int
    attachment_url: str | None = None
    questions_json: list[dict[str, Any]] = Field(default_factory=list)
    is_published: bool
    submission_status: str = "pending"  # pending | submitted | graded
    auto_score: int | None = None
    teacher_marks: int | None = None
    teacher_feedback: str = ""
    xp_awarded: int = 0
    submitted_at: datetime | None = None
    text_answer: str = ""
    answers_json: list[Any] = Field(default_factory=list)


class AcademyLandingResponse(BaseModel):
    available_xp: int
    total_earned_xp: int
    coins_balance: int
    level: int
    unlocked_count: int
    ongoing_count: int
    completed_count: int
    live_classes: list[AcademyClassOut]
    recorded_classes: list[AcademyClassOut]
    continue_watching: list[AcademyClassOut]
    recommendations: list[AcademyClassOut]
    upcoming_schedule: list[AcademyClassOut]
    pending_homework_count: int
    pending_quizzes_count: int


class AcademyMyClassesResponse(BaseModel):
    available_xp: int
    total_earned_xp: int
    level: int
    unlocked_count: int
    completed_count: int
    upcoming_count: int
    homework_pending_count: int
    homework_completed_count: int
    overall_viewing_percent: int
    attendance_percent: int
    avg_quiz_score_percent: int
    continue_watching: list[AcademyClassOut]
    unlocked_recorded: list[AcademyClassOut]
    unlocked_live: list[AcademyClassOut]
    completed_classes: list[AcademyClassOut]
    upcoming_enrolled: list[AcademyClassOut]
    recommendations: list[AcademyClassOut]


class AcademyUnlockResponse(BaseModel):
    unlocked: bool
    already_unlocked: bool = False
    xp_deducted: int = 0
    available_xp: int
    total_earned_xp: int
    message: str


class AcademyVideoTokenResponse(BaseModel):
    stream_url: str
    expires_in_seconds: int = 7200
    last_position_sec: float = 0.0


class AcademyVideoProgressRequest(BaseModel):
    position_sec: float = Field(ge=0.0)
    duration_sec: float = Field(ge=0.0)


class AcademyLiveDoubtOut(BaseModel):
    id: int
    class_id: int
    student_id: int
    student_name: str
    question_text: str
    status: str
    teacher_reply: str
    created_at: datetime


class AcademyDoubtCreateRequest(BaseModel):
    question_text: str = Field(min_length=2, max_length=600)


class AcademyHomeworkSubmitRequest(BaseModel):
    text_answer: str = ""
    attachment_url: str | None = None
    answers: list[Any] = Field(default_factory=list)


class AcademyQuizSubmitRequest(BaseModel):
    answers: list[Any]


class AcademySubmissionResultResponse(BaseModel):
    assignment_id: int
    status: str
    auto_score: int | None = None
    max_marks: int
    xp_earned: int
    available_xp: int
    total_earned_xp: int
    message: str
    assignment: AcademyAssignmentOut


# ── Admin Schemas ────────────────────────────────────────────────────────────


class AdminAcademyClassCreateRequest(BaseModel):
    class_type: str = Field(pattern="^(live|recorded)$")
    class_level: int = Field(ge=1, le=12)
    board: str = "All Boards"
    subject: str = Field(min_length=2, max_length=60)
    chapter: str = ""
    topic: str = ""
    title: str = Field(min_length=2, max_length=180)
    tamil_title: str = ""
    description: str = ""
    tamil_description: str = ""
    teacher_name: str = Field(min_length=2, max_length=120)
    language: str = Field(default="en", pattern="^(en|ta|both)$")
    thumbnail_url: str | None = None
    video_url: str | None = None
    materials_json: list[dict[str, Any]] = Field(default_factory=list)
    scheduled_at: datetime | None = None
    duration_minutes: int = Field(default=30, ge=5, le=240)
    required_xp: int = Field(default=0, ge=0, le=50000)
    reward_xp: int = Field(default=50, ge=0, le=5000)
    is_published: bool = False


class AdminAcademyAssignmentCreateRequest(BaseModel):
    academy_class_id: int | None = None
    kind: str = Field(pattern="^(homework|quiz)$")
    class_level: int = Field(ge=1, le=12)
    subject: str = Field(min_length=2, max_length=60)
    chapter: str = ""
    title: str = Field(min_length=2, max_length=180)
    tamil_title: str = ""
    instructions: str = ""
    due_date: datetime | None = None
    max_marks: int = Field(default=10, ge=1, le=200)
    xp_reward: int = Field(default=40, ge=0, le=2000)
    attachment_url: str | None = None
    questions_json: list[dict[str, Any]] = Field(default_factory=list)
    is_published: bool = False


class AdminGradeSubmissionRequest(BaseModel):
    teacher_marks: int = Field(ge=0, le=200)
    teacher_feedback: str = ""
    award_xp: bool = True
