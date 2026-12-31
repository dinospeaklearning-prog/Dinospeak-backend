"""Pydantic schemas for Live Quiz Mastery Stars, Trophy Room, Quiz Journey & Milestones."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class QuizAnswerReviewItemOut(BaseModel):
    question_index: int
    question_text: str
    options: list[str] = Field(default_factory=list)
    selected_index: int | None = None
    correct_index: int
    is_correct: bool = False
    status: Literal["correct", "incorrect", "unanswered"] = "unanswered"
    explanation: str = ""


class TrophyMilestoneOut(BaseModel):
    code: str
    tier: str
    title_en: str
    title_ta: str
    threshold_stars: int
    unlocked: bool = False
    unlocked_at: datetime | None = None
    celebrated_at: datetime | None = None
    total_stars_at_unlock: int | None = None
    course_name: str = ""
    batch_name: str = ""
    stars_remaining: int = 0


class NextTrophyTargetOut(BaseModel):
    code: str
    tier: str
    title_en: str
    title_ta: str
    threshold_stars: int
    current_stars: int
    stars_remaining: int
    progress_percent: int
    all_unlocked: bool = False


class QuizMasteryResultOut(BaseModel):
    live_quiz_id: int
    class_id: int | None = None
    quiz_title: str
    topic: str = ""
    course_name: str = ""
    batch_name: str = ""
    correct_answers: int = 0
    total_questions: int = 0
    accuracy_percent: int = 0
    stars_earned: int = 0
    today_stars: int = 0
    total_mastery_stars: int = 0
    xp_earned: int = 0
    completed_at: datetime
    encouraging_message_en: str = ""
    encouraging_message_ta: str = ""
    next_trophy: NextTrophyTargetOut
    newly_unlocked_trophies: list[TrophyMilestoneOut] = Field(default_factory=list)
    answer_review: list[QuizAnswerReviewItemOut] = Field(default_factory=list)


class TrophyRoomResponse(BaseModel):
    student_id: int
    student_name: str
    student_first_name: str
    total_mastery_stars: int = 0
    today_stars: int = 0
    unlocked_count: int = 0
    total_trophies: int = 5
    next_trophy: NextTrophyTargetOut
    trophies: list[TrophyMilestoneOut] = Field(default_factory=list)
    pending_celebration_trophy: TrophyMilestoneOut | None = None


class DailyStarPointOut(BaseModel):
    date_ist: str
    label: str
    stars: int = 0
    quizzes_count: int = 0


class QuizJourneyItemOut(BaseModel):
    id: int
    live_quiz_id: int
    class_id: int | None = None
    date_ist: str
    date_short_label: str
    quiz_title: str
    topic: str = ""
    course_name: str = ""
    batch_name: str = ""
    correct_answers: int = 0
    total_questions: int = 0
    accuracy_percent: int = 0
    stars_earned: int = 0
    xp_earned: int = 0
    completed_at: datetime


class QuizJourneyResponse(BaseModel):
    student_id: int
    student_name: str
    student_first_name: str
    total_mastery_stars: int = 0
    today_stars: int = 0
    quizzes_completed: int = 0
    next_trophy: NextTrophyTargetOut
    recent_quizzes: list[QuizJourneyItemOut] = Field(default_factory=list)
    daily_star_history: list[DailyStarPointOut] = Field(default_factory=list)
    milestones: list[TrophyMilestoneOut] = Field(default_factory=list)
