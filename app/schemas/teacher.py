"""Pydantic schemas for DinoSpeak Teacher Portal & Admin Teacher Management."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class TeacherLoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=1, max_length=200)
    remember_me: bool = False

    @field_validator("identifier")
    @classmethod
    def _normalize_identifier(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Email or username is required.")
        return cleaned


class TeacherForgotPasswordRequest(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=255)


class TeacherForgotPasswordResponse(BaseModel):
    status: str = "contact_admin"
    message: str
    tamil_message: str


class TeacherProfileOut(BaseModel):
    id: int
    teacher_code: str = ""
    username: str
    email: str
    full_name: str
    subject_specialty: str
    eligible_classes: list[int] = Field(default_factory=list)
    assigned_classes_label: str
    board_preference: str
    phone_number: str | None = None
    photo_url: str | None = None
    bio: str = ""
    preferred_language: Literal["en", "ta"] = "en"
    is_active: bool = True
    must_change_password: bool = False
    last_login_at: datetime | None = None
    created_at: datetime | None = None


class TeacherLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    remember_me: bool = False
    teacher: TeacherProfileOut


class TeacherProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=140)
    phone_number: str | None = Field(default=None, max_length=24)
    bio: str | None = Field(default=None, max_length=500)
    preferred_language: Literal["en", "ta"] | None = None


class TeacherPasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=200)
    new_password: str = Field(..., min_length=8, max_length=200)

    @field_validator("new_password")
    @classmethod
    def _strong_pw(cls, val: str) -> str:
        if len(val) < 8 or not any(c.isalpha() for c in val) or not any(c.isdigit() for c in val):
            raise ValueError("New password must be 8+ characters with both letters and numbers.")
        return val


class TeacherAssignedClassOut(BaseModel):
    id: int
    code: str
    title: str
    tamil_title: str = ""
    class_level: int
    class_label: str
    subject: str
    chapter: str = ""
    topic: str = ""
    description: str = ""
    board: str = ""
    language: str = "en"
    class_type: str = "live"
    status: str = "scheduled"
    display_status: str = "Scheduled"
    is_today: bool = False
    is_published: bool = True
    scheduled_at: datetime | None = None
    end_at: datetime | None = None
    scheduled_date_ist: str = ""
    start_time_ist: str = ""
    end_time_ist: str = ""
    duration_minutes: int = 30
    max_participants: int = 40
    student_count: int = 0
    teacher_id: int | None = None
    teacher_code: str = ""
    teacher_name: str = ""
    teacher_photo_url: str | None = None
    cancel_reason: str | None = None
    live_classroom_available: bool = False
    live_classroom_note: str = "Live classroom will be available in Step 5"


class TeacherStatsOut(BaseModel):
    total_assigned_classes: int = 0
    todays_classes_count: int = 0
    upcoming_classes_count: int = 0
    completed_classes_count: int = 0
    cancelled_classes_count: int = 0
    assigned_classes_count: int = 0
    my_students_count: int = 0
    attendance_percent: int | None = None


class TeacherDashboardOut(BaseModel):
    teacher: TeacherProfileOut
    stats: TeacherStatsOut
    todays_classes: list[TeacherAssignedClassOut] = Field(default_factory=list)
    upcoming_classes: list[TeacherAssignedClassOut] = Field(default_factory=list)
    completed_classes: list[TeacherAssignedClassOut] = Field(default_factory=list)
    notifications: list[str] = Field(default_factory=list)


class TeacherClassesListOut(BaseModel):
    assigned_classes: list[TeacherAssignedClassOut] = Field(default_factory=list)
    completed_classes: list[TeacherAssignedClassOut] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Step 2: Admin Teacher Management Schemas
# ---------------------------------------------------------------------------

def _validate_strong_password(pw: str) -> str:
    if len(pw) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(ch.isalpha() for ch in pw) or not any(ch.isdigit() for ch in pw):
        raise ValueError("Password must include both letters and numbers.")
    return pw


class AdminTeacherCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=140)
    email: str = Field(..., min_length=5, max_length=255)
    username: str = Field(..., min_length=3, max_length=64)
    phone_number: str = Field(..., min_length=7, max_length=24)
    password: str = Field(..., min_length=8, max_length=200)
    confirm_password: str = Field(..., min_length=8, max_length=200)
    subject_specialty: str = Field(..., min_length=2, max_length=120)
    eligible_classes: list[int] = Field(..., min_length=1, max_length=12)
    board_preference: str = Field(..., min_length=2, max_length=80)
    preferred_language: Literal["en", "ta"] = "en"
    is_active: bool = True
    bio: str = Field(default="", max_length=500)

    @field_validator("email")
    @classmethod
    def _clean_email(cls, val: str) -> str:
        clean = val.strip().lower()
        if "@" not in clean or "." not in clean.split("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        return clean

    @field_validator("username")
    @classmethod
    def _clean_username(cls, val: str) -> str:
        clean = val.strip().lower()
        if any(c.isspace() for c in clean):
            raise ValueError("Username cannot contain spaces.")
        return clean

    @field_validator("eligible_classes")
    @classmethod
    def _clean_classes(cls, vals: list[int]) -> list[int]:
        dedup = sorted({int(v) for v in vals if 1 <= int(v) <= 12})
        if not dedup:
            raise ValueError("Select at least one eligible class (Class 1–12).")
        return dedup

    @model_validator(mode="after")
    def _check_passwords(self) -> "AdminTeacherCreateRequest":
        _validate_strong_password(self.password)
        if self.password != self.confirm_password:
            raise ValueError("Temporary password and confirm password do not match.")
        return self


class AdminTeacherUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=140)
    email: str | None = Field(default=None, min_length=5, max_length=255)
    username: str | None = Field(default=None, min_length=3, max_length=64)
    phone_number: str | None = Field(default=None, min_length=7, max_length=24)
    subject_specialty: str | None = Field(default=None, min_length=2, max_length=120)
    eligible_classes: list[int] | None = Field(default=None, min_length=1, max_length=12)
    board_preference: str | None = Field(default=None, min_length=2, max_length=80)
    preferred_language: Literal["en", "ta"] | None = None
    is_active: bool | None = None
    bio: str | None = Field(default=None, max_length=500)

    @field_validator("email")
    @classmethod
    def _clean_opt_email(cls, val: str | None) -> str | None:
        if val is None:
            return None
        clean = val.strip().lower()
        if "@" not in clean or "." not in clean.split("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        return clean

    @field_validator("username")
    @classmethod
    def _clean_opt_user(cls, val: str | None) -> str | None:
        if val is None:
            return None
        clean = val.strip().lower()
        if any(c.isspace() for c in clean):
            raise ValueError("Username cannot contain spaces.")
        return clean

    @field_validator("eligible_classes")
    @classmethod
    def _clean_opt_classes(cls, vals: list[int] | None) -> list[int] | None:
        if vals is None:
            return None
        dedup = sorted({int(v) for v in vals if 1 <= int(v) <= 12})
        if not dedup:
            raise ValueError("Select at least one eligible class (Class 1–12).")
        return dedup


class AdminTeacherToggleStatusRequest(BaseModel):
    is_active: bool


class AdminTeacherResetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=200)
    confirm_password: str = Field(..., min_length=8, max_length=200)

    @model_validator(mode="after")
    def _check_pw(self) -> "AdminTeacherResetPasswordRequest":
        _validate_strong_password(self.new_password)
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirm password do not match.")
        return self


class AdminTeacherSummaryOut(BaseModel):
    id: int
    teacher_code: str
    username: str
    email: str
    full_name: str
    subject_specialty: str
    eligible_classes: list[int] = Field(default_factory=list)
    eligible_classes_label: str
    board_preference: str
    phone_number: str | None = None
    photo_url: str | None = None
    preferred_language: Literal["en", "ta"] = "en"
    is_active: bool
    must_change_password: bool
    created_at: datetime
    last_login_at: datetime | None = None


class AdminTeachersListOut(BaseModel):
    total_teachers: int
    active_teachers: int
    inactive_teachers: int
    total_subjects: int
    filtered_count: int
    page: int
    page_size: int
    total_pages: int
    available_subjects: list[str] = Field(default_factory=list)
    available_boards: list[str] = Field(default_factory=list)
    items: list[AdminTeacherSummaryOut] = Field(default_factory=list)


class AdminTeacherAuditItem(BaseModel):
    id: int
    action: str
    admin_username: str
    detail: str
    created_at: datetime


class AdminTeacherProfileStatsOut(BaseModel):
    assigned_classes_count: int = 0
    todays_classes_count: int = 0
    upcoming_classes_count: int = 0
    completed_classes_count: int = 0
    cancelled_classes_count: int = 0
    total_students_count: int = 0
    attendance_avg_percent: int | None = None
    classes_conducted_count: int = 0
    quizzes_created_count: int = 0


class AdminTeacherDetailOut(BaseModel):
    teacher: AdminTeacherSummaryOut
    bio: str = ""
    stats: AdminTeacherProfileStatsOut
    assigned_classes: list[TeacherAssignedClassOut] = Field(default_factory=list)
    recent_activity: list[AdminTeacherAuditItem] = Field(default_factory=list)
