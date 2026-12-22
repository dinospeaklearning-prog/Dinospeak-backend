"""Pydantic schemas for Step 4 Admin Class Allotment & Scheduling (Asia/Kolkata timezone)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.teacher import AdminTeacherSummaryOut, TeacherAssignedClassOut


class AdminAssignClassRequest(BaseModel):
    teacher_id: int = Field(..., ge=1)
    class_level: int = Field(..., ge=1, le=12)
    subject: str = Field(..., min_length=2, max_length=60)
    board: str = Field(..., min_length=2, max_length=80)
    language: Literal["en", "ta", "both"] = "en"
    chapter: str = Field(..., min_length=2, max_length=120)
    topic: str = Field(..., min_length=2, max_length=140)
    description: str = Field(..., min_length=3, max_length=1200)
    class_type: Literal["live", "recorded"] = "live"
    scheduled_date: str = Field(..., min_length=10, max_length=10)
    start_time: str = Field(..., min_length=5, max_length=5)
    end_time: str = Field(..., min_length=5, max_length=5)
    max_participants: int = Field(default=40, ge=1, le=500)
    publish: bool = True

    @field_validator("subject", "board", "chapter", "topic", "description")
    @classmethod
    def _clean_text(cls, value: str) -> str:
        return " ".join(value.strip().split())


class AdminScheduleUpdateRequest(BaseModel):
    teacher_id: int | None = Field(default=None, ge=1)
    class_level: int | None = Field(default=None, ge=1, le=12)
    subject: str | None = Field(default=None, min_length=2, max_length=60)
    board: str | None = Field(default=None, min_length=2, max_length=80)
    language: Literal["en", "ta", "both"] | None = None
    chapter: str | None = Field(default=None, min_length=2, max_length=120)
    topic: str | None = Field(default=None, min_length=2, max_length=140)
    description: str | None = Field(default=None, min_length=3, max_length=1200)
    class_type: Literal["live", "recorded"] | None = None
    scheduled_date: str | None = Field(default=None, min_length=10, max_length=10)
    start_time: str | None = Field(default=None, min_length=5, max_length=5)
    end_time: str | None = Field(default=None, min_length=5, max_length=5)
    max_participants: int | None = Field(default=None, ge=1, le=500)
    publish: bool | None = None


class AdminScheduleCancelRequest(BaseModel):
    reason: str = Field(default="Cancelled by administrator", min_length=2, max_length=300)


class ScheduledClassHistoryOut(BaseModel):
    id: int
    action: str
    admin_username: str
    detail: str
    created_at: datetime


class AdminSchedulingKPIsOut(BaseModel):
    total_scheduled: int = 0
    todays_classes: int = 0
    upcoming_classes: int = 0
    completed_classes: int = 0
    cancelled_classes: int = 0
    draft_classes: int = 0


class AdminSchedulingListOut(BaseModel):
    kpis: AdminSchedulingKPIsOut
    filtered_count: int
    page: int
    page_size: int
    total_pages: int
    teachers: list[AdminTeacherSummaryOut] = Field(default_factory=list)
    available_subjects: list[str] = Field(default_factory=list)
    available_boards: list[str] = Field(default_factory=list)
    items: list[TeacherAssignedClassOut] = Field(default_factory=list)
    calendar_items: list[TeacherAssignedClassOut] = Field(default_factory=list)


class AdminScheduleDetailOut(BaseModel):
    scheduled_class: TeacherAssignedClassOut
    history: list[ScheduledClassHistoryOut] = Field(default_factory=list)
