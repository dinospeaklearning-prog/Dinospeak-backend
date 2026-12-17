from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.study import StickyColorTheme


class PracticeQuestionOut(BaseModel):
    question: str = Field(..., min_length=3)
    hint: str = Field(..., min_length=2)
    answer: str = Field(..., min_length=1)


class AdminQuizQuestionOut(BaseModel):
    id: int
    question_order: int
    question_text: str
    options: list[str]
    correct_option_index: int
    explanation: str | None


class StudentQuizQuestionOut(BaseModel):
    """Student-facing quiz question (never exposes correct_option_index before submit)."""

    id: int
    question_order: int
    question_text: str
    options: list[str]


class LearningTopicCreateFromText(BaseModel):
    class_level: int = Field(..., ge=1, le=9)
    subject_id: int = Field(..., ge=1)
    chapter_id: int = Field(..., ge=1)
    title: str = Field(..., min_length=2, max_length=160)
    source_text: str = Field(..., min_length=20, max_length=30000)
    color_theme: StickyColorTheme | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        return " ".join(value.strip().split())


class LearningTopicCreateFromMaterial(BaseModel):
    material_id: int = Field(..., ge=1)
    title: str | None = Field(default=None, min_length=2, max_length=160)
    color_theme: StickyColorTheme | None = None


class LearningTopicUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    explanation: str | None = Field(default=None, min_length=10, max_length=5000)
    examples: list[str] | None = None
    practice_questions: list[PracticeQuestionOut] | None = None
    color_theme: StickyColorTheme | None = None


class AdminLearningTopicOut(BaseModel):
    id: int
    class_level: int
    subject_id: int
    subject_name: str
    chapter_id: int
    chapter_number: int
    chapter_title: str
    material_id: int | None
    topic_order: int
    title: str
    explanation: str
    examples: list[str]
    practice_questions: list[PracticeQuestionOut]
    source_type: str
    color_theme: StickyColorTheme
    is_published: bool
    quiz_questions: list[AdminQuizQuestionOut]
    created_at: datetime
    updated_at: datetime


class AdminTopicCreateResponse(BaseModel):
    engine: str
    topic: AdminLearningTopicOut


class StudentTopicSummaryOut(BaseModel):
    id: int
    topic_order: int
    title: str
    source_type: str
    color_theme: StickyColorTheme
    quiz_count: int
    best_score_percent: int | None
    best_stars: int


class StudentChapterTopicsOut(BaseModel):
    id: int
    chapter_number: int
    title: str
    topics: list[StudentTopicSummaryOut]


class StudentSubjectCardOut(BaseModel):
    id: int
    name: str
    description: str | None
    color_theme: StickyColorTheme
    chapters_count: int
    topics_count: int
    chapters: list[StudentChapterTopicsOut]


class StudentLearningDashboardResponse(BaseModel):
    student_name: str
    class_level: int
    class_label: str
    total_stars: int
    completed_quizzes: int
    subjects: list[StudentSubjectCardOut]


class StudentLearningTopicDetailOut(BaseModel):
    id: int
    class_level: int
    subject_id: int
    subject_name: str
    chapter_id: int
    chapter_number: int
    chapter_title: str
    topic_order: int
    title: str
    explanation: str
    examples: list[str]
    practice_questions: list[PracticeQuestionOut]
    source_type: str
    color_theme: StickyColorTheme
    quiz_questions: list[StudentQuizQuestionOut]
    best_score_percent: int | None
    best_stars: int


class QuizAnswerSubmission(BaseModel):
    question_id: int = Field(..., ge=1)
    selected_option_index: int = Field(..., ge=0, le=3)


class QuizSubmitRequest(BaseModel):
    answers: list[QuizAnswerSubmission] = Field(..., min_length=1)


class QuizQuestionFeedbackOut(BaseModel):
    question_id: int
    question_text: str
    selected_option_index: int
    correct_option_index: int
    is_correct: bool
    explanation: str | None


class QuizSubmitResponse(BaseModel):
    topic_id: int
    total_questions: int
    correct_answers: int
    score_percent: int
    stars_earned: int
    encouragement: str
    results: list[QuizQuestionFeedbackOut]
