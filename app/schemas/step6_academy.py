"""Pydantic schemas for Step 6: Live Quiz, Attendance, Leaderboard, Homework/Quizzes & Recorded Classes."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.mastery import QuizMasteryResultOut


class TeacherQuizQuestionIn(BaseModel):
    question_en: str = Field(..., min_length=2, max_length=600)
    question_ta: str = ""
    options_en: list[str] = Field(..., min_length=4, max_length=4)
    options_ta: list[str] = Field(default_factory=list)
    correct_index: int = Field(..., ge=0, le=3)
    explanation_en: str = Field(default="", max_length=600)
    points: int = Field(default=10, ge=1, le=200)
    time_limit_sec: int = Field(default=30, ge=10, le=300)

    @field_validator("options_en")
    @classmethod
    def _validate_opts(cls, opts: list[str]) -> list[str]:
        cleaned = [" ".join(str(o).strip().split()) for o in opts]
        if any(not o for o in cleaned):
            raise ValueError("All four answer options must be non-empty.")
        return cleaned


class TeacherAssignmentUpsertRequest(BaseModel):
    academy_class_id: int | None = None
    kind: Literal["quiz", "homework"] = "quiz"
    class_level: int = Field(..., ge=1, le=12)
    board: str = Field(default="Tamil Nadu State Board", min_length=2, max_length=80)
    subject: str = Field(..., min_length=2, max_length=60)
    chapter: str = Field(default="", max_length=120)
    topic: str = Field(default="", max_length=140)
    title: str = Field(..., min_length=2, max_length=180)
    tamil_title: str = ""
    instructions: str = Field(default="", max_length=1200)
    points_per_question: int = Field(default=10, ge=1, le=200)
    time_limit_sec: int = Field(default=30, ge=10, le=300)
    xp_reward: int = Field(default=40, ge=0, le=500)
    max_marks: int = Field(default=10, ge=1, le=1000)
    due_date: datetime | None = None
    publish: bool = True
    questions: list[TeacherQuizQuestionIn] = Field(default_factory=list)


class TeacherAssignmentOut(BaseModel):
    id: int
    academy_class_id: int | None = None
    teacher_id: int | None = None
    kind: str
    class_level: int
    class_label: str
    board: str
    subject: str
    chapter: str
    topic: str
    title: str
    tamil_title: str = ""
    instructions: str
    points_per_question: int
    time_limit_sec: int
    max_marks: int
    xp_reward: int
    status: str
    is_published: bool
    questions_count: int
    questions_json: list[dict[str, Any]] = Field(default_factory=list)
    course_name: str = ""
    batch_name: str = ""
    submissions_count: int = 0
    created_at: datetime


class LiveQuizLaunchRequest(BaseModel):
    assignment_id: int = Field(..., ge=1)
    auto_start_first: bool = True
    time_limit_override_sec: int | None = Field(default=None, ge=10, le=300)


class LiveQuizActionRequest(BaseModel):
    action: Literal["start_question", "end_question", "reveal_answer", "next_question", "end_quiz"]
    question_index: int | None = Field(default=None, ge=0)
    time_limit_sec: int | None = Field(default=None, ge=10, le=300)


class LiveQuizSubmitAnswerRequest(BaseModel):
    question_index: int = Field(..., ge=0)
    selected_index: int = Field(..., ge=0, le=3)


class LiveLeaderboardEntryOut(BaseModel):
    rank: int
    student_id: int
    student_name: str
    correct_answers: int
    total_questions: int
    points_earned: int
    total_response_ms: int = 0


class LiveQuizStateOut(BaseModel):
    live_quiz_id: int
    assignment_id: int | None = None
    title: str
    topic: str = ""
    course_name: str = ""
    batch_name: str = ""
    status: str  # active | completed
    total_questions: int
    current_question_index: int
    question_status: str  # idle | active | revealed | ended
    question_text: str = ""
    options: list[str] = Field(default_factory=list)
    points: int = 10
    time_limit_sec: int = 30
    seconds_remaining: int = 0
    question_deadline_at: datetime | None = None
    joined_count: int = 0
    self_joined: bool = False
    response_count: int = 0
    correct_index: int | None = None
    explanation: str = ""
    self_submitted: bool = False
    self_selected_index: int | None = None
    self_is_correct: bool | None = None
    self_points_earned: int = 0
    self_total_score: int = 0
    self_correct_count: int = 0
    leaderboard: list[LiveLeaderboardEntryOut] = Field(default_factory=list)
    mastery_result: QuizMasteryResultOut | None = None


class AttendancePolicyOut(BaseModel):
    present_min_percent: int = 75
    late_join_grace_minutes: int = 10
    min_duration_minutes: int = 5
    rule_summary: str = ""


class AttendancePolicyUpdateRequest(BaseModel):
    present_min_percent: int = Field(default=75, ge=25, le=100)
    late_join_grace_minutes: int = Field(default=10, ge=1, le=60)
    min_duration_minutes: int = Field(default=5, ge=1, le=60)


class AttendanceRecordOut(BaseModel):
    student_id: int
    student_name: str
    class_level: int
    class_id: int
    class_title: str
    subject: str
    session_id: int | None = None
    scheduled_date_ist: str = ""
    join_time: datetime | None = None
    leave_time: datetime | None = None
    rejoin_count: int = 0
    total_duration_seconds: int = 0
    actual_class_duration_seconds: int = 0
    attendance_percent: int = 0
    attendance_status: str = "absent"  # present | late | partial | absent
    is_late: bool = False


class TeacherAttendanceSummaryOut(BaseModel):
    policy: AttendancePolicyOut
    total_eligible_students: int = 0
    actual_attended_students: int = 0
    present_students: int = 0
    late_joiners: int = 0
    absent_students: int = 0
    average_attendance_percent: int = 0
    records: list[AttendanceRecordOut] = Field(default_factory=list)
    sessions: list[dict[str, Any]] = Field(default_factory=list)


class StudentCompletionResultOut(BaseModel):
    class_id: int
    title: str
    subject: str
    chapter: str = ""
    topic: str = ""
    teacher_name: str
    class_status: str
    actual_started_at: datetime | None = None
    actual_ended_at: datetime | None = None
    attendance_duration_seconds: int = 0
    actual_class_duration_seconds: int = 0
    attendance_percent: int = 0
    attendance_status: str = "absent"
    attendance_rule: str = ""
    quiz_conducted: bool = False
    quiz_title: str = ""
    quiz_score: int = 0
    quiz_correct_answers: int = 0
    quiz_total_questions: int = 0
    quiz_rank: int | None = None
    leaderboard: list[LiveLeaderboardEntryOut] = Field(default_factory=list)


class TeacherRecordingSaveRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=180)
    tamil_title: str = ""
    class_level: int = Field(..., ge=1, le=12)
    board: str = Field(..., min_length=2, max_length=80)
    subject: str = Field(..., min_length=2, max_length=60)
    chapter: str = Field(default="", max_length=120)
    topic: str = Field(default="", max_length=140)
    description: str = Field(default="", max_length=1200)
    language: Literal["en", "ta", "both"] = "en"
    video_url: str = Field(..., min_length=3, max_length=500)
    thumbnail_url: str | None = None
    duration_minutes: int = Field(default=15, ge=1, le=240)
    required_xp: int = Field(default=0, ge=0, le=5000)
    reward_xp: int = Field(default=40, ge=0, le=500)
    submit_for_review: bool = True


class RecordingClassOut(BaseModel):
    id: int
    code: str
    title: str
    tamil_title: str = ""
    class_level: int
    class_label: str
    board: str
    subject: str
    chapter: str
    topic: str
    description: str
    language: str
    teacher_id: int | None = None
    teacher_name: str
    thumbnail_url: str | None = None
    video_url: str | None = None
    duration_minutes: int
    required_xp: int
    reward_xp: int
    status: str  # draft | pending_review | published | rejected
    is_published: bool
    rejection_reason: str | None = None
    created_at: datetime


class AdminRecordingReviewRequest(BaseModel):
    action: Literal["approve_publish", "reject", "unpublish"]
    rejection_reason: str = Field(default="", max_length=300)
