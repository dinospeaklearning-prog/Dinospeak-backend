"""Pydantic schemas for DinoSpeak Courses, Manual Batches, Registrations & Live Access."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class CourseOut(BaseModel):
    id: int
    code: str
    name: str
    tamil_name: str = ""
    description: str = ""
    tamil_description: str = ""
    benefits: list[str] = Field(default_factory=list)
    tamil_benefits: list[str] = Field(default_factory=list)
    illustration_key: str = "vedic_maths"
    image_url: str | None = None
    duration_label: str = "8 Weeks"
    fee_amount: int = 0
    currency: str = "INR"
    is_active: bool = True
    # Student-specific registration & batch snapshot (populated on student endpoints)
    registration_id: int | None = None
    registration_status: str | None = None  # None | waiting_batch | enrolled | inactive
    batch_id: int | None = None
    batch_code: str | None = None
    batch_name: str | None = None
    teacher_name: str | None = None
    registered_count: int = 0
    waiting_count: int = 0
    batch_count: int = 0


class AdminCourseUpsertRequest(BaseModel):
    code: str | None = None
    name: str = Field(min_length=2, max_length=160)
    tamil_name: str = ""
    description: str = ""
    tamil_description: str = ""
    benefits: list[str] = Field(default_factory=list)
    tamil_benefits: list[str] = Field(default_factory=list)
    illustration_key: str = "vedic_maths"
    image_url: str | None = None
    duration_label: str = Field(default="8 Weeks", max_length=80)
    fee_amount: int = Field(default=0, ge=0)
    currency: str = "INR"
    is_active: bool = True


class CourseJoinResponse(BaseModel):
    registration_id: int
    course_id: int
    course_name: str
    status: str
    already_registered: bool = False
    message: str


class CourseRegistrationRowOut(BaseModel):
    registration_id: int
    student_id: int
    student_code: str
    student_name: str
    class_level: int
    email: str
    phone_number: str
    course_id: int
    course_name: str
    registered_at: datetime
    status: str  # pending_payment | waiting_batch | enrolled | inactive
    batch_id: int | None = None
    batch_code: str | None = None
    batch_name: str | None = None
    authorized_by_admin: bool = False
    enrollment_mode: str = "manual_unpaid"
    payment_required: bool = False
    payment_verified: bool = False
    payment_status: str = "deferred"
    refund_status: str = "none"
    transaction_reference: str | None = None
    fee_amount_snapshot: int = 0


class BatchStudentBriefOut(BaseModel):
    student_id: int
    student_code: str
    student_name: str
    class_level: int
    email: str
    phone_number: str
    joined_at: datetime
    attendance_percent: int = 0
    quiz_score_avg: int = 0
    learning_xp: int = 0


class CourseBatchOut(BaseModel):
    id: int
    course_id: int
    course_name: str
    batch_code: str
    batch_name: str
    teacher_id: int | None = None
    teacher_code: str | None = None
    teacher_name: str = "Unassigned"
    capacity: int
    assigned_count: int
    start_date: str = ""
    end_date: str = ""
    class_days: str = ""
    class_timing: str = ""
    status: str
    students: list[BatchStudentBriefOut] = Field(default_factory=list)


class AdminBatchCreateRequest(BaseModel):
    course_id: int = Field(ge=1)
    batch_name: str = Field(min_length=2, max_length=140)
    batch_code: str = Field(min_length=2, max_length=64)
    capacity: int = Field(default=20, ge=1, le=500)
    teacher_id: int = Field(ge=1)
    student_ids: list[int] = Field(default_factory=list)
    start_date: str = ""
    end_date: str = ""
    class_days: str = "Mon, Wed, Fri"
    class_timing: str = "04:00 PM - 05:00 PM"
    status: Literal["active", "inactive", "completed"] = "active"


class AdminBatchUpdateRequest(BaseModel):
    batch_name: str | None = Field(default=None, min_length=2, max_length=140)
    batch_code: str | None = Field(default=None, min_length=2, max_length=64)
    capacity: int | None = Field(default=None, ge=1, le=500)
    teacher_id: int | None = Field(default=None, ge=1)
    start_date: str | None = None
    end_date: str | None = None
    class_days: str | None = None
    class_timing: str | None = None
    status: Literal["active", "inactive", "completed"] | None = None


class AdminBatchStudentTransferRequest(BaseModel):
    student_id: int = Field(ge=1)
    target_batch_id: int = Field(ge=1)
    note: str = ""


class AdminScheduleCourseClassRequest(BaseModel):
    course_id: int = Field(ge=1)
    batch_id: int = Field(ge=1)
    teacher_id: int | None = None  # Defaults automatically from batch.teacher_id
    topic: str = Field(min_length=2, max_length=140)
    title: str = ""
    description: str = ""
    class_date: str = Field(min_length=8, max_length=16)  # YYYY-MM-DD
    start_time: str = Field(min_length=4, max_length=8)  # HH:MM (24h IST)
    end_time: str = Field(min_length=4, max_length=8)  # HH:MM (24h IST)
    publish_now: bool = True


class StudentMyCourseLessonOut(BaseModel):
    class_id: int
    title: str
    topic: str
    scheduled_date_ist: str = ""
    start_time_ist: str = ""
    end_time_ist: str = ""
    status: str  # live | scheduled | not_started | overdue | rescheduled | cancelled | completed
    lesson_bucket: str = "upcoming"  # live | upcoming | completed
    live_started: bool = False
    can_join: bool = False
    started_early: bool = False
    actual_started_at: datetime | None = None
    actual_ended_at: datetime | None = None
    attendance_status: str = "absent"
    attendance_percent: int = 0
    quiz_score_percent: int = 0


class StudentMyCourseOut(BaseModel):
    registration_id: int
    course_id: int
    course_code: str
    course_name: str
    tamil_course_name: str = ""
    illustration_key: str = "vedic_maths"
    image_url: str | None = None
    duration_label: str = ""
    registration_status: str  # waiting_batch | enrolled | inactive
    payment_status: str = "deferred"
    batch_id: int | None = None
    batch_code: str | None = None
    batch_name: str | None = None
    teacher_id: int | None = None
    teacher_name: str | None = None
    class_days: str | None = None
    class_timing: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    attendance_percent: int = 0
    quiz_performance_percent: int = 0
    course_progress_percent: int = 0
    lessons: list[StudentMyCourseLessonOut] = Field(default_factory=list)


class TeacherStudentRosterItemOut(BaseModel):
    student_id: int
    student_code: str
    student_name: str
    class_level: int
    course_id: int
    course_name: str
    batch_id: int
    batch_code: str
    batch_name: str
    attendance_percent: int = 0
    attended_classes: int = 0
    total_classes: int = 0
    quiz_performance_percent: int = 0
    learning_xp: int = 0
    learning_level: int = 1
    status: str = "active"
