from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

AdventureRoundStatus = Literal["completed", "current", "locked", "unpublished"]
QuestionKind = Literal[
    "choice",
    "missing_letters",
    "spelling",
    "sentence",
    "listening",
    "speaking",
]


class AdventureWorldSummaryOut(BaseModel):
    world_number: int
    world_name: str
    world_theme: str
    start_round: int
    end_round: int
    published_rounds_count: int
    completed_rounds_count: int
    total_stars_earned: int
    max_stars: int


class AdventureMapRoundNodeOut(BaseModel):
    round_number: int
    world_number: int
    world_name: str
    world_theme: str
    title: str
    activity_type: str
    status: AdventureRoundStatus
    is_published: bool
    min_pass_score: int
    xp_reward: int
    points_reward: int
    best_score_percent: int = 0
    latest_score_percent: int = 0
    attempts_count: int = 0
    best_stars: int = 0
    is_milestone: bool = False
    is_major_world_milestone: bool = False
    milestone_claimed: bool = False


class AdventureMilestoneOut(BaseModel):
    milestone_round: int
    world_number: int
    is_major_world_reward: bool
    title: str
    xp_reward: int
    points_reward: int
    stars_reward: int
    badge_code: str | None = None
    unlocked: bool
    claimed: bool
    claimed_at: datetime | None = None


class AdventureBadgeOut(BaseModel):
    code: str
    title: str
    description: str
    unlock_condition: str
    pose_key: str
    color_tone: str
    points_value: int
    unlocked: bool
    awarded_at: datetime | None = None
    progress_current: int = 0
    progress_target: int = 1
    progress_percent: int = 0


class AdventureMapResponse(BaseModel):
    student_id: int
    student_name: str
    class_level: int
    class_label: str
    grade_band: str
    total_rounds: int
    published_rounds_count: int
    completed_rounds_count: int
    current_round: int
    highest_completed_round: int
    resumable_round: int | None = None
    total_xp: int
    coins_balance: int
    level: int
    level_title: str
    total_stars: int
    streak_days: int
    unlocked_badges_count: int
    total_badges_count: int
    worlds: list[AdventureWorldSummaryOut]
    rounds: list[AdventureMapRoundNodeOut]
    milestones: list[AdventureMilestoneOut]
    badges: list[AdventureBadgeOut]


class AdventureQuestionStudentOut(BaseModel):
    id: str
    kind: QuestionKind
    prompt: str
    hint: str = ""
    options: list[str] = Field(default_factory=list)
    masked_word: str = ""
    letter_tiles: list[str] = Field(default_factory=list)
    shuffled_tokens: list[str] = Field(default_factory=list)
    audio_text: str = ""
    target_sentence: str = ""
    visual_emoji: str = "🦕"


class AdventurePlayRoundResponse(BaseModel):
    round_number: int
    world_number: int
    world_name: str
    world_theme: str
    title: str
    description: str
    activity_type: str
    grade_band: str
    min_pass_score: int
    xp_reward: int
    points_reward: int
    media_url: str | None = None
    audio_url: str | None = None
    is_replay: bool = False
    previous_best_score: int = 0
    previous_latest_score: int = 0
    previous_stars: int = 0
    attempts_count: int = 0
    saved_progress: dict[str, Any] = Field(default_factory=dict)
    questions: list[AdventureQuestionStudentOut]


class AdventureSaveProgressRequest(BaseModel):
    current_index: int = Field(default=0, ge=0, le=100)
    answers: dict[str, str] = Field(default_factory=dict)


class AdventureAnswerSubmitItem(BaseModel):
    question_id: str = Field(..., min_length=1, max_length=64)
    answer: str = Field(default="", max_length=1000)


class AdventureSubmitRequest(BaseModel):
    answers: list[AdventureAnswerSubmitItem]


class AdventureQuestionResultOut(BaseModel):
    question_id: str
    prompt: str
    is_correct: bool
    submitted_answer: str
    expected_answer: str
    explanation: str


class AdventureMilestoneRewardOut(BaseModel):
    milestone_round: int
    is_major_world_reward: bool
    title: str
    xp_awarded: int
    points_awarded: int
    stars_awarded: int
    badge_title: str | None = None


class AdventureSubmitResponse(BaseModel):
    round_number: int
    world_number: int
    world_name: str
    round_title: str
    passed: bool
    is_first_completion: bool
    is_replay: bool
    score_percent: int
    accuracy_percent: int
    correct_count: int
    total_count: int
    stars_earned: int
    previous_best_score: int
    best_score_percent: int
    xp_earned: int
    points_earned: int
    total_xp: int
    coins_balance: int
    level: int
    level_title: str
    total_stars: int
    completed_rounds_count: int
    total_rounds_count: int
    next_round_number: int | None = None
    next_round_unlocked: bool = False
    next_round_published: bool = False
    dino_message: str
    improvement_feedback: str = ""
    item_results: list[AdventureQuestionResultOut]
    newly_unlocked_badges: list[AdventureBadgeOut] = Field(default_factory=list)
    milestone_unlocked: AdventureMilestoneRewardOut | None = None


class AdventureBadgesResponse(BaseModel):
    student_id: int
    student_name: str
    class_level: int
    unlocked_count: int
    total_count: int
    collection_percent: int
    completed_rounds_count: int
    total_rounds_count: int
    badges: list[AdventureBadgeOut]
    milestones: list[AdventureMilestoneOut]


# ---- Admin Adventure World Management Schemas ----

class AdminAdventureQuestionInput(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    kind: QuestionKind = "choice"
    prompt: str = Field(..., min_length=2, max_length=600)
    hint: str = Field(default="", max_length=240)
    options: list[str] = Field(default_factory=list)
    masked_word: str = Field(default="", max_length=120)
    letter_tiles: list[str] = Field(default_factory=list)
    shuffled_tokens: list[str] = Field(default_factory=list)
    audio_text: str = Field(default="", max_length=500)
    target_sentence: str = Field(default="", max_length=400)
    visual_emoji: str = Field(default="🦕", max_length=16)
    correct_answer: str = Field(..., min_length=1, max_length=400)
    explanation: str = Field(default="", max_length=500)


class AdminAdventureRoundOut(BaseModel):
    id: int
    round_number: int
    world_number: int
    world_name: str
    world_theme: str
    title: str
    description: str
    activity_type: str
    min_pass_score: int
    xp_reward: int
    points_reward: int
    difficulty_mode: str
    is_published: bool
    media_url: str | None = None
    audio_url: str | None = None
    class_variants: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    question_count_by_band: dict[str, int] = Field(default_factory=dict)
    students_completed_count: int = 0
    total_attempts_count: int = 0
    average_score_percent: int = 0


class AdminAdventureRoundCreateRequest(BaseModel):
    round_number: int = Field(..., ge=1, le=500)
    world_number: int = Field(default=1, ge=1, le=50)
    world_name: str | None = Field(default=None, max_length=80)
    world_theme: str = Field(default="forest", max_length=40)
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    activity_type: str = Field(default="mixed_challenge", max_length=48)
    min_pass_score: int = Field(default=60, ge=0, le=100)
    xp_reward: int = Field(default=50, ge=0, le=1000)
    points_reward: int = Field(default=20, ge=0, le=500)
    difficulty_mode: str = Field(default="adaptive", max_length=24)
    is_published: bool = False
    media_url: str | None = Field(default=None, max_length=255)
    audio_url: str | None = Field(default=None, max_length=255)
    class_variants: dict[str, list[AdminAdventureQuestionInput]] = Field(default_factory=dict)


class AdminAdventureRoundUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    activity_type: str | None = Field(default=None, max_length=48)
    min_pass_score: int | None = Field(default=None, ge=0, le=100)
    xp_reward: int | None = Field(default=None, ge=0, le=1000)
    points_reward: int | None = Field(default=None, ge=0, le=500)
    difficulty_mode: str | None = Field(default=None, max_length=24)
    media_url: str | None = Field(default=None, max_length=255)
    audio_url: str | None = Field(default=None, max_length=255)
    class_variants: dict[str, list[AdminAdventureQuestionInput]] | None = None


class AdminAdventurePublishRequest(BaseModel):
    publish: bool = True
