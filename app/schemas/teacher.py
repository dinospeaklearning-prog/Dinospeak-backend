"""Pydantic schemas for DinoSpeak Teacher Portal (Step 1 Foundation)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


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
    username: str
    email: str
    full_name: str
    subject_specialty: str
    assigned_classes_label: str
    board_preference: str
    phone_number: str | None = None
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


class TeacherAssignedClassOut(BaseModel):
    id: int
    code: str
    title: str
    tamil_title: str = ""
    class_level: int
    class_label: str
    subject: str
    topic: str = ""
    board: str = ""
    class_type: str = "live"
    status: str = "scheduled"
    scheduled_at: datetime | None = None
    duration_minutes: int = 30
    student_count: int = 0


class TeacherStatsOut(BaseModel):
    todays_classes_count: int = 0
    upcoming_classes_count: int = 0
    completed_classes_count: int = 0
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
