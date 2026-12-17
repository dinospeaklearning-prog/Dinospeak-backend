from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class PronunciationPromptOut(BaseModel):
    id: str
    title: str
    target_text: str
    phonetic_tip: str
    grade_band: str


class ListeningExerciseOut(BaseModel):
    """Listening comprehension exercise (omits correct_option_index before submit)."""

    id: str
    title: str
    audio_story: str
    question: str
    options: list[str]
    grade_band: str


class ConversationScenarioOut(BaseModel):
    id: str
    title: str
    description: str
    opening_message: str


class SpeakingAttemptOut(BaseModel):
    id: int
    activity_type: str
    prompt_title: str
    target_text: str
    spoken_text: str
    input_mode: str
    accuracy_score: int
    stars_earned: int
    feedback: str
    created_at: datetime


class SpeakingOverviewResponse(BaseModel):
    student_name: str
    class_level: int
    class_label: str
    total_sessions: int
    average_score: int
    total_stars: int
    pronunciation_prompts: list[PronunciationPromptOut]
    listening_exercises: list[ListeningExerciseOut]
    conversation_scenarios: list[ConversationScenarioOut]
    recent_attempts: list[SpeakingAttemptOut]


class PronunciationEvaluateRequest(BaseModel):
    prompt_id: str = Field(..., min_length=2, max_length=64)
    spoken_text: str = Field(..., min_length=1, max_length=1000)
    input_mode: Literal["voice", "text"] = "voice"


class PronunciationEvaluateResponse(BaseModel):
    attempt_id: int
    prompt_id: str
    target_text: str
    spoken_text: str
    accuracy_score: int
    stars_earned: int
    matched_words: list[str]
    words_to_practice: list[str]
    feedback: str


class ListeningSubmitRequest(BaseModel):
    exercise_id: str = Field(..., min_length=2, max_length=64)
    selected_option_index: int | None = Field(default=None, ge=0, le=3)
    spoken_answer: str | None = Field(default=None, max_length=500)
    input_mode: Literal["voice", "text"] = "text"


class ListeningSubmitResponse(BaseModel):
    attempt_id: int
    exercise_id: str
    is_correct: bool
    correct_option_index: int
    accuracy_score: int
    stars_earned: int
    feedback: str


class ConversationMessageOut(BaseModel):
    id: int
    role: str
    message_text: str
    correction_tip: str | None
    created_at: datetime


class ConversationHistoryResponse(BaseModel):
    scenario: ConversationScenarioOut
    messages: list[ConversationMessageOut]


class ConversationTurnRequest(BaseModel):
    scenario_id: str = Field(..., min_length=2, max_length=48)
    message_text: str = Field(..., min_length=1, max_length=1000)
    input_mode: Literal["voice", "text"] = "voice"


class ConversationTurnResponse(BaseModel):
    engine: str
    clarity_score: int
    stars_earned: int
    student_message: ConversationMessageOut
    dino_message: ConversationMessageOut
