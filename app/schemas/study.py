from datetime import datetime
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.student import normalize_email, normalize_phone_number

StickyColorTheme = Literal[
    "sunny_amber",
    "dino_green",
    "sky_blue",
    "lavender",
    "berry_coral",
]

NoteSectionType = Literal[
    "summary",
    "revision",
    "definition",
    "formula",
    "concept",
    "exam_qa",
    "mind_map",
    "diagram",
    "sticky_note",
]

StudyLanguage = Literal["english", "tamil", "bilingual"]
ApprovalStatus = Literal["pending_review", "approved", "rejected"]
ProcessingStage = Literal[
    "idle",
    "queued",
    "uploading",
    "extracting",
    "headings",
    "analyzing",
    "generating",
    "diagrams",
    "exam_prep",
    "verifying",
    "rendering",
    "ready",
    "completed",
    "paused_quota",
    "failed",
]


class HeadingInventoryItem(BaseModel):
    id: str = ""
    heading: str
    level: int = 1
    page: int = 1
    covered: bool = False


def _coerce_optional_page_int(value: Any) -> int | None:
    """Safely extract first positive integer page reference from ints, lists, or strings like '3, 4'."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 1 else None
    if isinstance(value, float):
        iv = int(value)
        return iv if iv >= 1 else None
    if isinstance(value, (list, tuple)):
        for item in value:
            parsed = _coerce_optional_page_int(item)
            if parsed is not None:
                return parsed
        return None
    if isinstance(value, str):
        m = re.search(r"\d+", value)
        if m:
            iv = int(m.group(0))
            return iv if iv >= 1 else None
    return None


def _coerce_marks_int(value: Any) -> int:
    parsed = _coerce_optional_page_int(value)
    return parsed if parsed is not None and 1 <= parsed <= 20 else 2


class FormulaItem(BaseModel):
    name: str
    expression: str
    meaning: str = ""
    page_ref: int | None = None

    @field_validator("page_ref", mode="before")
    @classmethod
    def coerce_page_ref(cls, value: Any) -> int | None:
        return _coerce_optional_page_int(value)


class ExamQAItem(BaseModel):
    question: str
    answer: str
    marks: int = 2
    page_ref: int | None = None
    question_type: str = "practice"
    options: list[str] = Field(default_factory=list)
    source_label: str = "AI Practice"

    @field_validator("page_ref", mode="before")
    @classmethod
    def coerce_page_ref(cls, value: Any) -> int | None:
        return _coerce_optional_page_int(value)

    @field_validator("marks", mode="before")
    @classmethod
    def coerce_marks(cls, value: Any) -> int:
        return _coerce_marks_int(value)


VerificationStatus = Literal["pending", "pass", "warning", "fail"]


class QualityIssueOut(BaseModel):
    id: str = ""
    severity: Literal["fail", "warning", "info"] = "warning"
    category: str = "content_accuracy"
    summary: str = ""
    message: str = ""
    original_page: int | None = None
    generated_page: int | None = None
    suggestion: str = ""
    auto_fixed: bool = False
    auto_fixable: bool = False


class QualityCheckRowOut(BaseModel):
    key: str
    label: str
    status: VerificationStatus = "pending"
    detail: str = ""


class QualityReportOut(BaseModel):
    status: VerificationStatus = "pending"
    overall_status: VerificationStatus = "pending"
    summary: str = ""
    is_fallback_only: bool = False
    can_publish: bool = False
    verified_at: datetime | None = None
    source_pages_total: int = 0
    source_pages_covered: int = 0
    source_page_coverage_percent: int = 0
    generated_pdf_pages: int = 0
    formula_count: int = 0
    qa_count: int = 0
    textbook_qa_count: int = 0
    ai_practice_qa_count: int = 0
    issue_count: int = 0
    fail_count: int = 0
    warning_count: int = 0
    checks: list[QualityCheckRowOut] = Field(default_factory=list)
    issues: list[QualityIssueOut] = Field(default_factory=list)
    missing_content: list[str] = Field(default_factory=list)
    unresolved_count: int = 0
    auto_fixed_count: int = 0


class MindMapBranch(BaseModel):
    topic: str
    subpoints: list[str] = Field(default_factory=list)


class MindMapSpec(BaseModel):
    center: str
    branches: list[MindMapBranch] = Field(default_factory=list)


class DiagramNode(BaseModel):
    id: str
    label: str
    sublabel: str = ""


class DiagramSpec(BaseModel):
    title: str
    caption: str = ""
    diagram_type: str = "flowchart"
    nodes: list[DiagramNode] = Field(default_factory=list)
    arrows: list[list[str]] = Field(default_factory=list)


class SubjectCreate(BaseModel):
    class_level: int = Field(..., ge=1, le=12)
    name: str = Field(..., min_length=2, max_length=120)
    education_board: str = Field(default="CBSE", min_length=2, max_length=64)
    description: str | None = Field(default=None, max_length=400)

    @field_validator("name", "education_board")
    @classmethod
    def clean_name(cls, value: str) -> str:
        trimmed = " ".join(value.strip().split())
        if len(trimmed) < 2:
            raise ValueError("Value must be at least 2 characters.")
        return trimmed


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    class_level: int
    name: str
    education_board: str = "CBSE"
    description: str | None
    created_at: datetime


class ChapterCreate(BaseModel):
    subject_id: int = Field(..., ge=1)
    chapter_number: int = Field(..., ge=1, le=200)
    title: str = Field(..., min_length=2, max_length=160)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        trimmed = " ".join(value.strip().split())
        if len(trimmed) < 2:
            raise ValueError("Chapter title must be at least 2 characters.")
        return trimmed


class ChapterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    chapter_number: int
    title: str
    created_at: datetime


class StudyMaterialOut(BaseModel):
    id: int
    class_level: int
    subject_id: int
    subject_name: str
    chapter_id: int
    chapter_number: int
    chapter_title: str
    title: str
    original_filename: str
    file_size_bytes: int
    page_count: int
    extracted_text_preview: str
    extracted_text: str = ""
    education_board: str = "CBSE"
    language: StudyLanguage = "english"
    processing_stage: ProcessingStage = "completed"
    processing_error: str | None = None
    ai_engine_used: str = "local-extractive-fallback"
    is_scanned_pdf: bool = False
    rendered_page_count: int = 0
    processed_page_count: int = 0
    generated_page_count: int = 0
    published_page_count: int = 0
    published_version: int = 0
    heading_inventory: list[HeadingInventoryItem] = Field(default_factory=list)
    total_headings_count: int = 0
    covered_headings_count: int = 0
    heading_coverage_percent: int = 0
    missing_topics: list[str] = Field(default_factory=list)
    progress_percent: int = 0
    generation_status: str = "idle"
    generation_stage_label: str = ""
    generation_method_label: str = "Local Extractive Fallback"
    is_published: bool = False
    published_at: datetime | None = None
    verification_status: VerificationStatus = "pending"
    verification_summary: str = ""
    verified_at: datetime | None = None
    is_fallback_only: bool = False
    quality_report: QualityReportOut = Field(default_factory=QualityReportOut)
    notes_count: int
    published_notes_count: int
    uploaded_by: str
    created_at: datetime


class MaterialStatusOut(BaseModel):
    material_id: int
    processing_stage: ProcessingStage
    processing_error: str | None = None
    ai_engine_used: str
    is_scanned_pdf: bool
    page_count: int
    rendered_page_count: int
    processed_page_count: int = 0
    generated_page_count: int = 0
    published_page_count: int = 0
    published_version: int = 0
    total_headings_count: int = 0
    covered_headings_count: int = 0
    heading_coverage_percent: int = 0
    missing_topics: list[str] = Field(default_factory=list)
    progress_percent: int = 0
    generation_status: str = "idle"
    generation_stage_label: str = ""
    generation_method_label: str = "Local Extractive Fallback"
    is_published: bool = False
    published_at: datetime | None = None
    verification_status: VerificationStatus = "pending"
    verification_summary: str = ""
    verified_at: datetime | None = None
    is_fallback_only: bool = False
    quality_report: QualityReportOut = Field(default_factory=QualityReportOut)
    notes_count: int
    published_notes_count: int


class AIStudyNoteOut(BaseModel):
    id: int
    material_id: int
    class_level: int
    subject_id: int
    subject_name: str
    chapter_id: int
    chapter_number: int
    chapter_title: str
    note_order: int
    title: str
    summary: str
    keywords: list[str]
    definitions: list[str]
    examples: list[str]
    color_theme: StickyColorTheme
    section_type: NoteSectionType = "sticky_note"
    language: StudyLanguage = "english"
    source_pages: list[int] = Field(default_factory=list)
    formulas: list[FormulaItem] = Field(default_factory=list)
    exam_qas: list[ExamQAItem] = Field(default_factory=list)
    mind_map: MindMapSpec | None = None
    diagram_spec: DiagramSpec | None = None
    approval_status: ApprovalStatus = "approved"
    review_feedback: str | None = None
    ai_provider: str = "local-extractive-fallback"
    is_published: bool
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AIStudyNoteUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    summary: str | None = Field(default=None, min_length=5, max_length=4000)
    keywords: list[str] | None = None
    definitions: list[str] | None = None
    examples: list[str] | None = None
    color_theme: StickyColorTheme | None = None
    section_type: NoteSectionType | None = None
    language: StudyLanguage | None = None
    source_pages: list[int] | None = None
    formulas: list[FormulaItem] | None = None
    exam_qas: list[ExamQAItem] | None = None
    mind_map: MindMapSpec | None = None
    diagram_spec: DiagramSpec | None = None

    @field_validator("keywords", "definitions", "examples")
    @classmethod
    def clean_string_list(cls, items: list[str] | None) -> list[str] | None:
        if items is None:
            return None
        return [item.strip() for item in items if item and item.strip()]


class MaterialExtractedTextUpdate(BaseModel):
    extracted_text: str = Field(..., min_length=10, max_length=100_000)


class PublishToggleRequest(BaseModel):
    publish: bool = True


class RejectNoteRequest(BaseModel):
    reason: str = Field(default="Needs review or editing before publishing.", min_length=2, max_length=500)


class GenerateNotesResponse(BaseModel):
    material_id: int
    engine: str
    generation_method_label: str = "Local Extractive Fallback"
    generation_status: str = "ready"
    generation_stage_label: str = ""
    progress_percent: int = 100
    generated_count: int
    processed_page_count: int = 0
    generated_page_count: int = 0
    total_headings_count: int = 0
    covered_headings_count: int = 0
    heading_coverage_percent: int = 0
    missing_topics: list[str] = Field(default_factory=list)
    verification_status: VerificationStatus = "pending"
    verification_summary: str = ""
    is_fallback_only: bool = False
    quality_report: QualityReportOut = Field(default_factory=QualityReportOut)
    notes: list[AIStudyNoteOut]


class GenerateSmartNotesRequest(BaseModel):
    language: StudyLanguage | None = None
    education_board: str | None = Field(default=None, max_length=64)
    background: bool = False
    resume: bool = False
    allow_fallback: bool = True
    regenerate_missing_only: bool = False


class StudentAccessRequest(BaseModel):
    email: str | None = Field(default=None, max_length=255)
    phone_number: str | None = Field(default=None, max_length=20)
    password: str | None = Field(default=None, min_length=4, max_length=128)
    passcode: str | None = Field(default=None, min_length=4, max_length=64)
    class_level: int | None = Field(default=None, ge=1, le=12)
    remember_me: bool = False

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_email(value)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_phone_number(value)

    @field_validator("password", "passcode")
    @classmethod
    def validate_secret(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if len(trimmed) < 4:
            raise ValueError("Enter your valid password.")
        return trimmed

    @model_validator(mode="after")
    def require_identity_and_secret(self) -> "StudentAccessRequest":
        if not self.email and not self.phone_number:
            raise ValueError("Enter your registered email address or mobile number.")
        if not self.password and not self.passcode:
            raise ValueError("Password is required.")
        return self


class StudentAccessResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    student_id: int
    student_name: str
    email: str | None = None
    phone_number: str
    class_level: int
    class_label: str
    location: str = ""
    account_status: str = "active"
    last_login_at: datetime | None = None


class StudentPublishedNoteOut(BaseModel):
    id: int
    material_id: int
    class_level: int
    subject_id: int
    subject_name: str
    education_board: str = "CBSE"
    chapter_id: int
    chapter_number: int
    chapter_title: str
    note_order: int
    title: str
    summary: str
    keywords: list[str]
    definitions: list[str]
    examples: list[str]
    color_theme: StickyColorTheme
    section_type: NoteSectionType = "sticky_note"
    language: StudyLanguage = "english"
    source_pages: list[int] = Field(default_factory=list)
    formulas: list[FormulaItem] = Field(default_factory=list)
    exam_qas: list[ExamQAItem] = Field(default_factory=list)
    mind_map: MindMapSpec | None = None
    diagram_spec: DiagramSpec | None = None
    ai_provider: str = "local-extractive-fallback"
    published_at: datetime | None


class StudentMaterialRef(BaseModel):
    id: int
    title: str
    subject_id: int
    chapter_id: int
    education_board: str = "CBSE"
    language: StudyLanguage = "english"
    material_type: Literal["ai_smart_notes", "direct_pdf"] = "ai_smart_notes"
    description: str | None = None
    smart_notes_page_count: int = 1
    published_notes_count: int = 0
    published_version: int = 1
    published_at: datetime | None = None


DirectPdfStatus = Literal["draft", "published", "unpublished"]


class DirectPdfOut(BaseModel):
    id: int
    class_level: int
    education_board: str = "CBSE"
    subject_id: int
    subject_name: str
    chapter_id: int
    chapter_number: int
    chapter_title: str
    title: str
    language: StudyLanguage = "english"
    description: str | None = None
    original_filename: str
    file_size_bytes: int
    page_count: int
    status: DirectPdfStatus = "draft"
    is_published: bool = False
    uploaded_by: str = "admin"
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None = None


class DirectPdfUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    class_level: int | None = Field(default=None, ge=1, le=12)
    education_board: str | None = Field(default=None, min_length=2, max_length=64)
    subject_id: int | None = Field(default=None, ge=1)
    chapter_id: int | None = Field(default=None, ge=1)
    language: StudyLanguage | None = None
    description: str | None = Field(default=None, max_length=2000)


class DirectPdfPublishRequest(BaseModel):
    publish: bool = True


class DirectPdfViewerInfoOut(BaseModel):
    direct_pdf_id: int
    title: str
    class_level: int
    education_board: str = "CBSE"
    subject_name: str
    chapter_number: int
    chapter_title: str
    language: StudyLanguage = "english"
    description: str | None = None
    original_filename: str
    page_count: int
    published_at: datetime | None = None


class StudentChapterRef(BaseModel):
    id: int
    chapter_number: int
    title: str


class StudentSubjectRef(BaseModel):
    id: int
    name: str
    education_board: str = "CBSE"
    chapters: list[StudentChapterRef]


class StudentNotesFeedResponse(BaseModel):
    student_name: str
    class_level: int
    class_label: str
    is_senior_hub: bool = False
    subjects: list[StudentSubjectRef]
    materials: list[StudentMaterialRef] = Field(default_factory=list)
    notes: list[StudentPublishedNoteOut]


class StudentPdfViewerInfoOut(BaseModel):
    material_id: int
    title: str
    class_level: int
    subject_name: str
    chapter_number: int
    chapter_title: str
    page_count: int
    has_original_pdf: bool = False
    original_page_count: int = 0
