from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

GameType = Literal["word_scramble", "vocab_match", "sentence_builder", "grammar_quest"]


class ScramblePuzzleOut(BaseModel):
    id: str
    scrambled: str
    hint: str
    category: str
    letter_count: int


class VocabPairOut(BaseModel):
    id: str
    word: str
    options: list[str]


class SentencePuzzleOut(BaseModel):
    id: str
    prompt_hint: str
    shuffled_tokens: list[str]


class GrammarQuestionOut(BaseModel):
    id: str
    question: str
    options: list[str]
    grammar_rule: str


class GameChallengeOut(BaseModel):
    id: str
    game_type: GameType
    title: str
    subtitle: str
    grade_band: str
    points_reward: int
    scramble_puzzles: list[ScramblePuzzleOut] = Field(default_factory=list)
    vocab_pairs: list[VocabPairOut] = Field(default_factory=list)
    sentence_puzzles: list[SentencePuzzleOut] = Field(default_factory=list)
    grammar_questions: list[GrammarQuestionOut] = Field(default_factory=list)


class RewardBadgeOut(BaseModel):
    id: int
    code: str
    title: str
    description: str
    category: str
    points_value: int
    badge_icon_key: str
    color_tone: str
    unlocked: bool
    awarded_at: datetime | None = None
    earned_via: str | None = None


class ActivityProgressOut(BaseModel):
    activity_key: str
    label: str
    activity_type: str
    status: str
    attempts_count: int
    best_score_percent: int


class RecentGameAttemptOut(BaseModel):
    id: int
    game_type: str
    challenge_title: str
    score_percent: int
    correct_count: int
    total_count: int
    points_earned: int
    stars_earned: int
    created_at: datetime


class ShopItemOut(BaseModel):
    code: str
    title: str
    description: str
    emoji: str
    cost_coins: int
    owned: bool
    category: str = "accessory"
    visual_key: str = "hat_explorer"
    color_hex: str = "#10B981"
    image_url: str | None = None
    fit_config: dict[str, Any] = Field(default_factory=dict)
    is_equipped: bool = False


class ShopBuyRequest(BaseModel):
    item_code: str = Field(..., min_length=1, max_length=48)


class ShopBuyResponse(BaseModel):
    item: ShopItemOut
    coins_balance: int
    message: str


class DailyActivityItemOut(BaseModel):
    date: str
    day_label: str
    count: int = 0


class UnifiedProgressSummary(BaseModel):
    total_xp: int
    available_xp: int = 0
    coins_balance: int = 0
    level: int
    level_title: str
    next_level_xp: int
    xp_in_current_level: int
    total_stars: int
    quiz_attempts_count: int
    speaking_attempts_count: int
    game_attempts_count: int
    published_notes_count: int
    unlocked_badges_count: int
    total_badges_count: int
    streak_days: int = 0
    lessons_completed: int = 0
    lessons_total: int = 0
    practice_completed: int = 0
    practice_target: int = 10
    accuracy_percent: int = 0
    assessed_count: int = 0
    daily_goal_completed: int = 0
    daily_goal_target: int = 5
    weekly_activity: list[DailyActivityItemOut] = Field(default_factory=list)
    activities: list[ActivityProgressOut]


class GamesHubResponse(BaseModel):
    student_id: int
    student_name: str
    class_level: int
    class_label: str
    progress: UnifiedProgressSummary
    challenges: list[GameChallengeOut]
    badges: list[RewardBadgeOut]
    recent_games: list[RecentGameAttemptOut]
    shop_items: list[ShopItemOut] = Field(default_factory=list)


class GameAnswerItem(BaseModel):
    item_id: str = Field(..., min_length=1, max_length=64)
    answer: str = Field(..., min_length=0, max_length=300)


class GameSubmitRequest(BaseModel):
    challenge_id: str = Field(..., min_length=1, max_length=64)
    answers: list[GameAnswerItem] = Field(..., min_length=1, max_length=12)


class GameItemFeedbackOut(BaseModel):
    item_id: str
    is_correct: bool
    submitted_answer: str
    expected_answer: str
    explanation: str


class GameSubmitResponse(BaseModel):
    attempt: RecentGameAttemptOut
    feedback_message: str
    item_results: list[GameItemFeedbackOut]
    newly_unlocked_badges: list[RewardBadgeOut]
    progress: UnifiedProgressSummary


class ClassEngagementItem(BaseModel):
    class_level: int
    class_label: str
    students_count: int
    quiz_attempts: int
    speaking_attempts: int
    game_attempts: int
    badges_unlocked: int


class LeaderboardEntryOut(BaseModel):
    student_id: int
    full_name: str
    class_level: int
    total_xp: int
    badges_count: int
    games_played: int


class AdminEngagementSummaryResponse(BaseModel):
    total_students: int
    total_quiz_attempts: int
    total_speaking_attempts: int
    total_game_attempts: int
    total_badges_unlocked: int
    class_breakdown: list[ClassEngagementItem]
    top_learners: list[LeaderboardEntryOut]
    badges_catalog: list[RewardBadgeOut]
