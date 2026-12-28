from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

ModuleKey = Literal[
    "ai_tutor",
    "speaking",
    "pronunciation",
    "listening",
    "grammar",
    "vocabulary",
    "reading",
    "word_games",
    "english_games",
]

AccessoryCategory = Literal[
    "hat",
    "crown",
    "glasses",
    "scarf",
    "tshirt",
    "shirt",
    "jacket",
    "hoodie",
    "bowtie",
    "backpack",
    "headphones",
    "shoes",
    "costume",
    "accessory",
    "extra",
]


class ModuleSummaryOut(BaseModel):
    module_key: str
    title: str
    tamil_title: str
    description: str
    emoji: str
    color_hex: str
    mandatory_rounds: int = 20
    published_rounds: int
    unpublished_additional_rounds: int = 0
    completed_rounds: int
    current_round_number: int
    progress_percent: int


class StudentModulesOverviewResponse(BaseModel):
    student_id: int
    student_name: str
    class_level: int
    total_completed_rounds: int
    total_published_rounds: int
    recommended_module_key: str
    recommended_round_number: int
    modules: list[ModuleSummaryOut]


class StudentModuleRoundOut(BaseModel):
    id: int
    module_key: str
    round_number: int
    class_scope: int
    title: str
    description: str
    difficulty: str
    min_pass_score: int
    xp_reward: int
    coins_reward: int
    is_mandatory: bool
    status: Literal["completed", "unlocked", "locked"]
    best_score_percent: int = 0
    stars_earned: int = 0
    attempts_count: int = 0
    audio_text: str = ""
    audio_url: str | None = None
    explanation: str = ""
    content: dict[str, Any] = Field(default_factory=dict)


class ModuleRoundSubmitRequest(BaseModel):
    answers: list[str] = Field(default_factory=list)
    selected_indices: list[int] = Field(default_factory=list)
    spoken_text: str = ""


class ModuleRoundItemFeedback(BaseModel):
    index: int
    correct: bool
    submitted: str
    expected: str
    explanation: str = ""


class SpeakingAnswerEvaluateRequest(BaseModel):
    round_number: int = Field(..., ge=1)
    question_index: int = Field(default=0, ge=0)
    spoken_text: str = Field(default="", max_length=2000)
    prompt_text: str = Field(default="", max_length=1000)
    example_sentence: str = Field(default="", max_length=1000)
    keywords: list[str] = Field(default_factory=list)
    language: Literal["en", "ta"] = "en"


class SpeakingAnswerEvaluateResponse(BaseModel):
    accepted: bool
    score_percent: int
    word_count: int
    matched_keywords: list[str] = Field(default_factory=list)
    corrected_sentence: str
    feedback_points: list[str] = Field(default_factory=list)
    grammar_tip: str
    engine_source: str


class PronunciationWordEvaluateRequest(BaseModel):
    round_number: int = Field(..., ge=1)
    word_index: int = Field(default=0, ge=0)
    target_word: str = Field(..., min_length=1, max_length=120)
    recognized_word: str = Field(default="", max_length=250)
    phonetic: str = Field(default="", max_length=120)
    syllables: str = Field(default="", max_length=120)
    pronunciation_tip: str = Field(default="", max_length=400)
    has_audio_recording: bool = False
    language: Literal["en", "ta"] = "en"


class PronunciationWordEvaluateResponse(BaseModel):
    matched: bool
    recognized_word: str
    target_word: str
    match_status: Literal["exact", "close", "mismatch", "audio_only", "empty"]
    headline: str
    feedback_points: list[str] = Field(default_factory=list)
    pronunciation_guidance: str
    limitation_note: str
    engine_source: str


class AudioTranscribeResponse(BaseModel):
    transcript: str = ""
    audible: bool = False
    status: Literal["ok", "silent", "quota_exceeded", "unavailable"] = "unavailable"
    error_code: str = ""
    message: str = ""
    engine_source: str = "dinospeak-stt-fallback"


class ModuleAICoachRequest(BaseModel):
    round_number: int = Field(..., ge=1)
    question_index: int = Field(default=0, ge=0)
    action: Literal["hint", "explain", "improve", "summary_feedback"] = "explain"
    question_text: str = Field(default="", max_length=1000)
    student_answer: str = Field(default="", max_length=1500)
    expected_answer: str = Field(default="", max_length=1000)
    passage_text: str = Field(default="", max_length=4000)
    word: str = Field(default="", max_length=120)
    language: Literal["en", "ta"] = "en"


class ModuleAICoachResponse(BaseModel):
    action: str
    hint_text: str
    explanation_en: str
    explanation_ta: str
    improved_answer: str
    is_ai_available: bool
    engine_source: str


class ModuleRoundSubmitResponse(BaseModel):
    module_key: str
    round_number: int
    passed: bool
    score_percent: int
    stars_earned: int
    xp_earned: int
    coins_earned: int
    next_round_unlocked: int | None = None
    feedback_message: str
    item_feedback: list[ModuleRoundItemFeedback] = Field(default_factory=list)
    coins_balance: int
    total_xp: int
    streak_days: int


# --- Admin Learning Rounds Management ---

class AdminModuleRoundOut(BaseModel):
    id: int
    module_key: str
    class_scope: int
    round_number: int
    title: str
    description: str
    difficulty: str
    min_pass_score: int
    xp_reward: int
    coins_reward: int
    is_published: bool
    is_mandatory: bool
    audio_text: str = ""
    audio_url: str | None = None
    explanation: str = ""
    class_variants: dict[str, Any] = Field(default_factory=dict)
    completed_students_count: int = 0
    total_attempts_count: int = 0
    average_score_percent: int = 0


class AdminModuleRoundCreateRequest(BaseModel):
    module_key: ModuleKey
    class_scope: int = Field(default=0, ge=0, le=12)
    round_number: int | None = Field(default=None, ge=1)
    title: str = Field(..., min_length=3, max_length=180)
    description: str = Field(default="", max_length=1000)
    difficulty: str = Field(default="medium", max_length=24)
    min_pass_score: int = Field(default=60, ge=0, le=100)
    xp_reward: int = Field(default=50, ge=0, le=1000)
    coins_reward: int = Field(default=20, ge=0, le=500)
    audio_text: str = Field(default="", max_length=2000)
    audio_url: str | None = Field(default=None, max_length=255)
    explanation: str = Field(default="", max_length=2000)
    class_variants: dict[str, Any] = Field(default_factory=dict)
    is_published: bool = False


class AdminModuleRoundUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, max_length=1000)
    difficulty: str | None = Field(default=None, max_length=24)
    min_pass_score: int | None = Field(default=None, ge=0, le=100)
    xp_reward: int | None = Field(default=None, ge=0, le=1000)
    coins_reward: int | None = Field(default=None, ge=0, le=500)
    audio_text: str | None = Field(default=None, max_length=2000)
    audio_url: str | None = Field(default=None, max_length=255)
    explanation: str | None = Field(default=None, max_length=2000)
    class_variants: dict[str, Any] | None = None


class AdminBulkPublishRoundsRequest(BaseModel):
    module_key: ModuleKey
    class_scope: int = Field(default=0, ge=0, le=12)
    round_numbers: list[int] = Field(..., min_length=1)
    publish: bool = True


# --- Dino Accessories Shop & Admin Management ---

class DinoAccessoryOut(BaseModel):
    id: int
    code: str
    title: str
    description: str
    category: str
    icon_emoji: str
    visual_key: str
    color_hex: str
    image_url: str | None = None
    fit_config: dict[str, Any] = Field(default_factory=dict)
    price_coins: int
    is_published: bool
    is_active: bool
    owned: bool = False
    is_equipped: bool = False


class StudentShopCatalogResponse(BaseModel):
    coins_balance: int
    equipped_codes: list[str] = Field(default_factory=list)
    equipped_accessories: list[DinoAccessoryOut] = Field(default_factory=list)
    items: list[DinoAccessoryOut] = Field(default_factory=list)


class EquipAccessoryRequest(BaseModel):
    item_code: str = Field(..., min_length=2, max_length=48)
    equip: bool = True


class SaveLookRequest(BaseModel):
    equipped_codes: list[str] = Field(default_factory=list)


class AdminAccessoryCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=48)
    title: str = Field(..., min_length=2, max_length=100)
    description: str = Field(default="", max_length=500)
    category: AccessoryCategory = "accessory"
    icon_emoji: str = Field(default="🧢", max_length=16)
    visual_key: str = Field(default="hat_explorer", max_length=48)
    color_hex: str = Field(default="#10B981", max_length=16)
    image_url: str | None = Field(default=None, max_length=500)
    fit_config: dict[str, Any] = Field(default_factory=dict)
    price_coins: int = Field(default=50, ge=0, le=5000)
    is_published: bool = True

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        return v.strip().upper().replace(" ", "_")


class AdminAccessoryUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    category: AccessoryCategory | None = None
    icon_emoji: str | None = Field(default=None, max_length=16)
    visual_key: str | None = Field(default=None, max_length=48)
    color_hex: str | None = Field(default=None, max_length=16)
    image_url: str | None = Field(default=None, max_length=500)
    fit_config: dict[str, Any] | None = None
    price_coins: int | None = Field(default=None, ge=0, le=5000)
    is_published: bool | None = None
    is_active: bool | None = None


class AdminRewardCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=48)
    title: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=4, max_length=400)
    category: str = Field(default="milestone", max_length=24)
    points_value: int = Field(default=40, ge=0, le=1000)
    badge_icon_key: str = Field(default="trophy", max_length=48)
    color_tone: str = Field(default="amber", max_length=24)

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        return v.strip().upper().replace(" ", "_")


from app.schemas.student import normalize_phone_number

class AdminRewardUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, min_length=4, max_length=400)
    points_value: int | None = Field(default=None, ge=0, le=1000)
    is_active: bool | None = None


class StudentForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=255)
    phone_number: str = Field(..., min_length=10, max_length=20)
    class_level: int = Field(..., ge=1, le=12)
    new_password: str = Field(..., min_length=6, max_length=128)
    confirm_password: str = Field(..., min_length=6, max_length=128)

    @field_validator("phone_number")
    @classmethod
    def validate_fp_phone(cls, val: str) -> str:
        return normalize_phone_number(val)

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, val: str, info: Any) -> str:
        if "new_password" in info.data and val != info.data["new_password"]:
            raise ValueError("Passwords do not match.")
        return val
