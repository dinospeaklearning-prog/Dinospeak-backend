from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class FunZoneOverviewResponse(BaseModel):
    drawing_templates_count: int
    drawing_completed_count: int = 0
    drawing_lessons_count: int
    my_artworks_count: int
    lessons_completed_count: int
    tracing_total_count: int
    tracing_completed_count: int
    stories_total_count: int
    stories_completed_count: int
    rhymes_total_count: int
    rhymes_completed_count: int
    coins_balance: int
    total_xp: int
    level: int


class DrawingTemplateOut(BaseModel):
    id: int
    code: str
    round_number: int = 1
    mode: str
    category: str
    title: str
    tamil_title: str
    description: str
    svg_paths_json: dict[str, Any]
    image_url: str | None = None
    language: str
    class_min: int
    class_max: int
    is_published: bool
    completed: bool = False
    unlocked: bool = True
    best_score: int = 0
    attempts_count: int = 0


class StudentArtworkOut(BaseModel):
    id: int
    title: str
    mode: str
    template_code: str | None = None
    canvas_data: str
    thumbnail_url: str
    xp_awarded: int
    coins_awarded: int
    created_at: datetime
    updated_at: datetime


class DrawingCatalogResponse(BaseModel):
    templates: list[DrawingTemplateOut]
    lessons: list[DrawingTemplateOut]
    artworks: list[StudentArtworkOut]
    completed_lesson_codes: list[str]


class SaveArtworkRequest(BaseModel):
    artwork_id: int | None = None
    title: str = Field(min_length=1, max_length=140)
    mode: str = Field(default="free", pattern="^(free|colouring|lesson)$")
    template_code: str | None = None
    canvas_data: str = Field(min_length=10, max_length=4_500_000)
    thumbnail_url: str = Field(min_length=10, max_length=1_500_000)


class FunRewardResult(BaseModel):
    xp_earned: int = 0
    coins_earned: int = 0
    coins_balance: int
    total_xp: int
    level: int
    message: str


class SaveArtworkResponse(BaseModel):
    artwork: StudentArtworkOut
    reward: FunRewardResult


class DrawingRoundCompleteRequest(BaseModel):
    canvas_data: str = Field(min_length=10, max_length=4_500_000)
    thumbnail_url: str = Field(min_length=10, max_length=1_500_000)
    score: int = Field(ge=0, le=100)
    interior_coverage_pct: int = Field(ge=0, le=100)
    outside_spill_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    distinct_colors_count: int = Field(default=1, ge=0, le=50)
    colored_pixels_count: int = Field(default=0, ge=0, le=5_000_000)


class DrawingRoundCompleteResponse(BaseModel):
    accepted: bool
    completed: bool
    score: int
    best_score: int
    next_round_code: str | None = None
    artwork: StudentArtworkOut | None = None
    reward: FunRewardResult


class TracingItemOut(BaseModel):
    id: int
    code: str
    category: str
    label: str
    word_hint: str
    tamil_hint: str
    illustration_key: str
    stroke_guides_json: dict[str, Any]
    difficulty: int
    language: str
    class_min: int
    class_max: int
    is_published: bool
    completed: bool = False
    best_coverage: int = 0
    attempts_count: int = 0


class TracingCatalogResponse(BaseModel):
    items: list[TracingItemOut]
    completed_count: int
    total_count: int
    last_item_code: str | None = None
    coins_balance: int
    total_xp: int
    level: int


class TracingCompleteRequest(BaseModel):
    item_code: str = Field(min_length=1, max_length=80)
    coverage_percent: int = Field(ge=0, le=100)
    points_drawn: int = Field(ge=0, le=50000)
    accuracy_percent: int = Field(default=100, ge=0, le=100)
    off_path_ratio: float = Field(default=0.0, ge=0.0, le=1.0)


class TracingCompleteResponse(BaseModel):
    accepted: bool
    completed: bool
    best_coverage: int
    reward: FunRewardResult


class StorySummaryOut(BaseModel):
    id: int
    code: str
    category: str
    title_en: str
    title_ta: str
    description: str = ""
    cover_key: str
    cover_image_url: str | None = None
    thumbnail_url: str | None = None
    video_url: str | None = None
    youtube_video_id: str | None = None
    has_real_cartoon_video: bool = False
    duration_seconds: int = 0
    subtitles_vtt: str | None = None
    moral_en: str
    moral_ta: str
    language_mode: str
    class_min: int
    class_max: int
    is_published: bool
    page_count: int
    last_page_number: int = 1
    read_completed: bool = False
    quiz_completed: bool = False
    quiz_score_percent: int = 0


class StoryPageOut(BaseModel):
    id: int
    page_number: int
    text_en: str
    text_ta: str
    illustration_key: str
    illustration_image_url: str | None = None
    audio_en_url: str | None = None
    audio_ta_url: str | None = None


class StoryQuizQuestionOut(BaseModel):
    id: int
    question_order: int
    question_en: str
    question_ta: str
    options_en_json: list[str]
    options_ta_json: list[str]
    correct_index: int
    explanation_en: str
    explanation_ta: str


class StoryDetailResponse(BaseModel):
    story: StorySummaryOut
    pages: list[StoryPageOut]
    quiz_questions: list[StoryQuizQuestionOut]


class StoryProgressRequest(BaseModel):
    last_page_number: int = Field(ge=1, le=100)
    mark_read_completed: bool = False


class StoryQuizSubmitRequest(BaseModel):
    selected_indices: list[int]


class StoryQuizSubmitResponse(BaseModel):
    score_percent: int
    correct_count: int
    total_questions: int
    passed: bool
    reward: FunRewardResult


class RhymeOut(BaseModel):
    id: int
    code: str
    category: str
    language: str
    title: str
    tamil_title: str
    description: str = ""
    illustration_key: str
    illustration_image_url: str | None = None
    thumbnail_url: str | None = None
    audio_url: str | None = None
    video_url: str | None = None
    youtube_video_id: str | None = None
    has_vocal_track: bool = False
    has_real_cartoon_video: bool = False
    duration_seconds: float
    lyrics_timed_json: list[dict[str, Any]]
    class_min: int
    class_max: int
    is_published: bool
    listened_completed: bool = False
    sing_along_completed: bool = False
    play_count: int = 0


class RhymeListResponse(BaseModel):
    rhymes: list[RhymeOut]
    completed_count: int
    coins_balance: int
    total_xp: int
    level: int


class RhymeProgressRequest(BaseModel):
    listened_completed: bool = False
    sing_along_completed: bool = False


class AdminTemplateUpsertRequest(BaseModel):
    code: str | None = None
    mode: str = Field(default="colouring", pattern="^(colouring|lesson)$")
    category: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=2, max_length=140)
    tamil_title: str = ""
    description: str = ""
    svg_paths_json: dict[str, Any] = Field(default_factory=dict)
    image_url: str | None = None
    language: str = "both"
    class_min: int = Field(default=1, ge=1, le=12)
    class_max: int = Field(default=12, ge=1, le=12)
    is_published: bool = True


class AdminTracingUpsertRequest(BaseModel):
    code: str | None = None
    category: str = Field(min_length=2, max_length=32)
    label: str = Field(min_length=1, max_length=64)
    word_hint: str = ""
    tamil_hint: str = ""
    illustration_key: str = "star"
    stroke_guides_json: dict[str, Any] = Field(default_factory=dict)
    difficulty: int = Field(default=1, ge=1, le=3)
    language: str = "both"
    class_min: int = Field(default=1, ge=1, le=12)
    class_max: int = Field(default=12, ge=1, le=12)
    is_published: bool = True


class AdminStoryPageInput(BaseModel):
    page_number: int = Field(ge=1, le=50)
    text_en: str = Field(min_length=3)
    text_ta: str = Field(min_length=1)
    illustration_key: str = "forest_scene"
    illustration_image_url: str | None = None
    audio_en_url: str | None = None
    audio_ta_url: str | None = None


class AdminStoryQuizInput(BaseModel):
    question_order: int = 1
    question_en: str = Field(min_length=3)
    question_ta: str = Field(min_length=1)
    options_en_json: list[str] = Field(min_length=2)
    options_ta_json: list[str] = Field(min_length=2)
    correct_index: int = Field(ge=0, le=5)
    explanation_en: str = ""
    explanation_ta: str = ""


class AdminStoryUpsertRequest(BaseModel):
    code: str | None = None
    category: str = Field(min_length=2, max_length=32)
    title_en: str = Field(min_length=2, max_length=160)
    title_ta: str = Field(min_length=1, max_length=200)
    description: str = ""
    cover_key: str = "kind_dino"
    cover_image_url: str | None = None
    video_url: str | None = None
    duration_seconds: int = Field(default=180, ge=0, le=3600)
    has_real_cartoon_video: bool = False
    subtitles_vtt: str | None = None
    moral_en: str = ""
    moral_ta: str = ""
    language_mode: str = Field(default="en", pattern="^(en|ta|both)$")
    class_min: int = Field(default=1, ge=1, le=12)
    class_max: int = Field(default=12, ge=1, le=12)
    is_published: bool = True
    pages: list[AdminStoryPageInput] = Field(default_factory=list)
    quiz_questions: list[AdminStoryQuizInput] = Field(default_factory=list)


class AdminRhymeUpsertRequest(BaseModel):
    code: str | None = None
    category: str = Field(min_length=2, max_length=32)
    language: str = Field(default="en", pattern="^(en|ta)$")
    title: str = Field(min_length=2, max_length=160)
    tamil_title: str = ""
    description: str = ""
    illustration_key: str = "abc_song"
    illustration_image_url: str | None = None
    audio_url: str | None = None
    video_url: str | None = None
    has_vocal_track: bool = False
    has_real_cartoon_video: bool = False
    duration_seconds: float = Field(default=120.0, ge=5.0, le=3600.0)
    lyrics_timed_json: list[dict[str, Any]] = Field(default_factory=list)
    class_min: int = Field(default=1, ge=1, le=12)
    class_max: int = Field(default=12, ge=1, le=12)
    is_published: bool = True
