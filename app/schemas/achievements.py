"""Pydantic schemas for DinoSpeak Verified Student Achievements & Social Sharing."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class StudentAchievementOut(BaseModel):
    id: int
    achievement_key: str
    category: str
    template_key: str
    title_en: str
    title_ta: str
    subtitle_en: str
    subtitle_ta: str
    description_en: str
    description_ta: str
    congrats_en: str
    congrats_ta: str
    source_type: str
    source_id: str
    course_name: str | None = None
    module_key: str | None = None
    world_number: int | None = None
    world_name: str | None = None
    badge_code: str | None = None
    rank_position: int | None = None
    score_correct: int | None = None
    score_total: int | None = None
    score_percent: int | None = None
    streak_days: int | None = None
    rounds_completed: int | None = None
    rounds_total: int | None = None
    level_number: int | None = None
    level_title: str | None = None
    xp_earned: int = 0
    coins_earned: int = 0
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    achieved_at: datetime
    celebrated_at: datetime | None = None
    shared_count: int = 0
    last_shared_at: datetime | None = None


class StudentAchievementsResponse(BaseModel):
    privacy_default_name: str
    privacy_first_name: str
    total_count: int
    uncelebrated_count: int
    achievements: list[StudentAchievementOut] = Field(default_factory=list)
    uncelebrated_queue: list[StudentAchievementOut] = Field(default_factory=list)


class AchievementSyncResponse(BaseModel):
    newly_unlocked_count: int
    newly_unlocked: list[StudentAchievementOut] = Field(default_factory=list)
    uncelebrated_queue: list[StudentAchievementOut] = Field(default_factory=list)
    total_count: int


class AchievementActionResponse(BaseModel):
    ok: bool = True
    achievement: StudentAchievementOut


class AchievementShareLogRequest(BaseModel):
    platform: str = Field(default="image_preview", max_length=32)
    name_mode: str = Field(default="first_name", max_length=24)
