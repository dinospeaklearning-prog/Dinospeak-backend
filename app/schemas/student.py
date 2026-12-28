from datetime import datetime
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

INDIAN_LOCAL_10_RE = re.compile(r"^[6-9][0-9]{9}$")
EMAIL_VALID_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
HAS_ALPHA_OR_TAMIL_RE = re.compile(r"[A-Za-z\u0B80-\u0BFF]")


def normalize_email(value: str) -> str:
    """Trim whitespace, lowercase, and validate email address format."""
    cleaned = value.strip().lower()
    if not cleaned or not EMAIL_VALID_RE.match(cleaned):
        raise ValueError("Enter a valid email address.")
    return cleaned


def extract_indian_mobile_10(value: str) -> str:
    """Validate strict Indian mobile number (10 digits starting 6-9, optional +91 prefix) and return 10 digits."""
    raw = (value or "").strip()
    if not raw:
        raise ValueError("Please enter your mobile number.")

    if raw.startswith("+91"):
        rest = raw[3:].lstrip(" -")
    else:
        rest = raw

    if not rest:
        raise ValueError("Please enter your mobile number.")
    if not re.fullmatch(r"[0-9]+", rest):
        raise ValueError("Enter a valid Indian mobile number starting with 6, 7, 8 or 9.")
    if len(rest) != 10:
        raise ValueError("Mobile number must contain exactly 10 digits.")
    if not INDIAN_LOCAL_10_RE.match(rest):
        raise ValueError("Enter a valid Indian mobile number starting with 6, 7, 8 or 9.")
    return rest


def normalize_phone_number(value: str) -> str:
    """Validate an Indian mobile number (optional leading +91) and normalize to +91XXXXXXXXXX."""
    return f"+91{extract_indian_mobile_10(value)}"


def phone_lookup_candidates(value: str) -> list[str]:
    """Return canonical stored variants (10-digit and +91-prefixed) for Indian mobile matching."""
    raw = (value or "").strip()
    try:
        ten_digits = extract_indian_mobile_10(raw)
        return [ten_digits, f"+91{ten_digits}"]
    except ValueError:
        cleaned = re.sub(r"[\s\-()]+", "", raw)
        return [cleaned] if cleaned else []


class StudentCreate(BaseModel):
    """Input payload for student registration."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: str | None = Field(default=None, max_length=255)
    phone_number: str = Field(..., min_length=10, max_length=20)
    class_level: int = Field(..., ge=1, le=12)
    location: str = Field(default="", max_length=160)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    confirm_password: str | None = Field(default=None, max_length=128)
    passcode: str | None = Field(default=None, min_length=4, max_length=64)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Enter a valid email address.")
        return normalize_email(trimmed)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if len(trimmed) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        return trimmed

    @field_validator("passcode")
    @classmethod
    def validate_passcode(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if len(trimmed) < 4:
            raise ValueError("Passcode must be at least 4 characters.")
        return trimmed

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        trimmed = " ".join(value.strip().split())
        if len(trimmed) < 2 or not HAS_ALPHA_OR_TAMIL_RE.search(trimmed):
            raise ValueError("Full name must contain at least 2 letters.")
        return trimmed

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str) -> str:
        return normalize_phone_number(value)

    @field_validator("location")
    @classmethod
    def validate_location(cls, value: str) -> str:
        return " ".join(value.strip().split())

    @model_validator(mode="after")
    def validate_credentials(self) -> "StudentCreate":
        if self.password is not None:
            if not self.email:
                raise ValueError("Email address is required for registration.")
            if self.confirm_password is None or self.password != self.confirm_password.strip():
                raise ValueError("Password and Confirm Password must match.")
            ten_digits = phone_lookup_candidates(self.phone_number)[0]
            self.phone_number = f"+91{ten_digits}"
        elif not self.passcode:
            raise ValueError("Password (minimum 8 characters) is required.")
        return self


class StudentRegistrationResponse(BaseModel):
    """Safe confirmation + centralized session token returned after registration."""

    id: int
    full_name: str
    email: str | None = None
    phone_number: str
    class_level: int
    class_label: str
    location: str = ""
    account_status: str = "active"
    created_at: datetime
    last_login_at: datetime | None = None
    message: str
    access_token: str | None = None
    token_type: str = "bearer"
    expires_in: int | None = None


class StudentSessionProfile(BaseModel):
    """Authenticated student profile + live DB progress retrieved from PostgreSQL."""

    id: int
    full_name: str
    email: str | None = None
    phone_number: str
    class_level: int
    class_label: str
    location: str = ""
    account_status: str = "active"
    created_at: datetime
    last_login_at: datetime | None = None
    total_xp: int = 0
    coins_balance: int = 0
    streak_days: int = 0
    lessons_completed: int = 0
    lessons_total: int = 0
    practice_completed: int = 0
    practice_target: int = 10
    level: int = 1
    level_title: str = "Hatchling Explorer"
    unlocked_badges_count: int = 0
    total_badges_count: int = 15
    equipped_accessories: list[dict[str, Any]] = Field(default_factory=list)


class StudentProfileCompleteRequest(BaseModel):
    """Safe authenticated profile completion for legacy accounts missing email/location."""

    email: str = Field(..., min_length=5, max_length=255)
    location: str | None = Field(default=None, max_length=160)

    @field_validator("email")
    @classmethod
    def validate_complete_email(cls, value: str) -> str:
        return normalize_email(value)


class StudentProfileUpdateRequest(BaseModel):
    """Authenticated edit-profile payload allowing permitted identity fields only (never class/coins/XP)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    phone_number: str = Field(..., min_length=10, max_length=20)
    current_password: str | None = Field(default=None, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_edit_full_name(cls, value: str) -> str:
        trimmed = " ".join(value.strip().split())
        if len(trimmed) < 2 or not HAS_ALPHA_OR_TAMIL_RE.search(trimmed):
            raise ValueError("Full name must contain at least 2 letters.")
        return trimmed

    @field_validator("email")
    @classmethod
    def validate_edit_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("phone_number")
    @classmethod
    def validate_edit_phone(cls, value: str) -> str:
        return normalize_phone_number(value)


class StudentPasscodeUpdate(BaseModel):
    """Admin-only payload to set or reset a student's login passcode."""

    passcode: str = Field(..., min_length=4, max_length=64)

    @field_validator("passcode")
    @classmethod
    def validate_admin_passcode(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) < 4:
            raise ValueError("Passcode must be at least 4 characters.")
        return trimmed


class StudentOut(BaseModel):
    """Full student record exposed only to authenticated admins."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str | None = None
    phone_number: str
    class_level: int
    class_label: str
    location: str = ""
    account_status: str = "active"
    created_at: datetime
    last_login_at: datetime | None = None
    quiz_attempts: int = 0
    speaking_attempts: int = 0
    games_played: int = 0
    best_game_score: int = 0
    total_xp: int = 0
    coins_balance: int = 0
    streak_days: int = 0
    progress_percent: int = 0
    badges_count: int = 0

    @classmethod
    def from_orm_student(
        cls,
        student,
        *,
        quiz_attempts: int = 0,
        speaking_attempts: int = 0,
        games_played: int = 0,
        best_game_score: int = 0,
        total_xp: int = 0,
        coins_balance: int = 0,
        streak_days: int = 0,
        progress_percent: int = 0,
        badges_count: int = 0,
    ) -> "StudentOut":
        return cls(
            id=student.id,
            full_name=student.full_name,
            email=getattr(student, "email", None),
            phone_number=student.phone_number,
            class_level=student.class_level,
            class_label=f"Class {student.class_level}",
            location=student.location or "",
            account_status=getattr(student, "account_status", "active") or "active",
            created_at=student.created_at,
            last_login_at=getattr(student, "last_login_at", None),
            quiz_attempts=quiz_attempts,
            speaking_attempts=speaking_attempts,
            games_played=games_played,
            best_game_score=best_game_score,
            total_xp=total_xp,
            coins_balance=coins_balance,
            streak_days=streak_days,
            progress_percent=progress_percent,
            badges_count=badges_count,
        )


class DailyCountItem(BaseModel):
    date: str
    label: str
    count: int


class DailyActivityItem(BaseModel):
    date: str
    label: str
    quizzes: int
    speaking: int
    games: int
    total: int


class AdminGameScoreItem(BaseModel):
    id: int
    student_id: int
    student_name: str
    class_level: int
    game_type: str
    challenge_title: str
    score_percent: int
    points_earned: int
    created_at: datetime


class ClassCountItem(BaseModel):
    class_level: int
    label: str
    count: int


class ClassStudentGroup(BaseModel):
    class_level: int
    label: str
    count: int
    students: list[StudentOut]


class AdminDashboardResponse(BaseModel):
    total_students: int
    filtered_count: int
    today_registrations: int = 0
    active_students_count: int = 0
    total_pdfs: int = 0
    total_notes: int = 0
    draft_notes: int = 0
    published_notes: int = 0
    total_quiz_attempts: int = 0
    total_speaking_attempts: int = 0
    total_game_attempts: int = 0
    total_xp_earned: int = 0
    gemini_configured: bool = False
    gemini_model: str = "auto"
    ai_status: str = "configuration_required"
    ai_status_label: str = "Configuration Required"
    ai_status_detail: str = ""
    fallback_active: bool = True
    page: int = 1
    page_size: int = 10
    total_pages: int = 1
    class_counts: list[ClassCountItem]
    class_groups: list[ClassStudentGroup]
    students: list[StudentOut]
    recent_registrations: list[StudentOut] = Field(default_factory=list)
    registration_trends: list[DailyCountItem] = Field(default_factory=list)
    weekly_learning_activity: list[DailyActivityItem] = Field(default_factory=list)
    recent_game_scores: list[AdminGameScoreItem] = Field(default_factory=list)


class AdminStudentsPageResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[StudentOut]


class StudentDetailQuizItem(BaseModel):
    id: int
    topic_id: int
    topic_title: str
    score_percent: int
    correct_answers: int
    total_questions: int
    stars_earned: int
    submitted_at: datetime


class StudentDetailSpeakingItem(BaseModel):
    id: int
    activity_type: str
    prompt_title: str
    accuracy_score: int
    stars_earned: int
    created_at: datetime


class StudentDetailGameItem(BaseModel):
    id: int
    game_type: str
    challenge_title: str
    score_percent: int
    points_earned: int
    stars_earned: int
    created_at: datetime


class StudentDetailBadgeItem(BaseModel):
    code: str
    title: str
    category: str
    points_value: int
    awarded_at: datetime | None = None


class AdminStudentDetailResponse(BaseModel):
    id: int
    full_name: str
    email: str | None = None
    phone_number: str
    class_level: int
    class_label: str
    location: str = ""
    account_status: str = "active"
    created_at: datetime
    last_login_at: datetime | None = None
    total_xp: int = 0
    coins_balance: int = 0
    streak_days: int = 0
    level: int = 1
    level_title: str = "Hatchling Explorer"
    progress_percent: int = 0
    total_stars: int = 0
    completed_activities_count: int = 0
    quiz_attempts_count: int = 0
    avg_quiz_score: int = 0
    speaking_attempts_count: int = 0
    listening_attempts_count: int = 0
    avg_speaking_score: int = 0
    games_played_count: int = 0
    best_game_score: int = 0
    badges: list[StudentDetailBadgeItem] = Field(default_factory=list)
    recent_quizzes: list[StudentDetailQuizItem] = Field(default_factory=list)
    recent_speaking: list[StudentDetailSpeakingItem] = Field(default_factory=list)
    recent_games: list[StudentDetailGameItem] = Field(default_factory=list)


class AdminClassSummaryItem(BaseModel):
    class_level: int
    label: str
    students_count: int
    active_students_count: int
    materials_count: int
    generated_notes_count: int
    published_notes_count: int
    learning_topics_count: int
    published_topics_count: int
    avg_progress_percent: int
    students: list[StudentOut] = Field(default_factory=list)


class ScheduledFeatureItem(BaseModel):
    step: str
    title: str
    description: str
    status: str = "scheduled"


class AdminAIStatusResponse(BaseModel):
    ai_status: str
    ai_status_label: str
    ai_status_detail: str
    gemini_configured: bool = False
    gemini_model: str = "auto"
    fallback_active: bool = True
    free_tier_only: bool = True
    cooldown_seconds_remaining: int = 0
    last_verified_at: datetime | None = None


class AdminSecuritySettingsResponse(BaseModel):
    active_admin_username: str
    active_admin_count: int
    inactive_admin_count: int
    active_sessions_count: int
    last_login_at: datetime | None = None
    gemini_configured: bool = False
    gemini_model: str = "auto"
    ai_status: str = "configuration_required"
    ai_status_label: str = "Configuration Required"
    ai_status_detail: str = ""
    fallback_active: bool = True
    scheduled_features: list[ScheduledFeatureItem] = Field(default_factory=list)


class AdminLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=200)

    @field_validator("username")
    @classmethod
    def validate_admin_username(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Admin username is required.")
        return trimmed


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str
