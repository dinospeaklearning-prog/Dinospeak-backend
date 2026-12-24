"""SQLAlchemy ORM models for Dino Fun Zone (Drawing & Colouring, Trace with Dino, Storytelling, Rhymes)."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FunDrawingTemplate(Base):
    """Published/draft colouring book templates and step-by-step drawing lessons."""

    __tablename__ = "fun_drawing_templates"
    __table_args__ = (
        CheckConstraint("class_min >= 1 AND class_min <= 12", name="fun_draw_cls_min_range"),
        CheckConstraint("class_max >= 1 AND class_max <= 12", name="fun_draw_cls_max_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    mode: Mapped[str] = mapped_column(String(24), nullable=False, server_default="colouring", index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    tamil_title: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    svg_paths_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, server_default="both")
    class_min: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    class_max: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="12")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FunStudentArtwork(Base):
    """Student's private saved artwork in My Art Gallery."""

    __tablename__ = "fun_student_artworks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    mode: Mapped[str] = mapped_column(String(24), nullable=False, server_default="free")
    template_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    canvas_data: Mapped[str] = mapped_column(Text, nullable=False)
    thumbnail_url: Mapped[str] = mapped_column(Text, nullable=False)
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    coins_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class FunTracingItem(Base):
    """Alphabets, Tamil letters, numbers, shapes, patterns, and words for Trace with Dino."""

    __tablename__ = "fun_tracing_items"
    __table_args__ = (
        CheckConstraint("class_min >= 1 AND class_min <= 12", name="fun_trace_cls_min_range"),
        CheckConstraint("class_max >= 1 AND class_max <= 12", name="fun_trace_cls_max_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(64), nullable=False)
    word_hint: Mapped[str] = mapped_column(String(140), nullable=False, server_default="")
    tamil_hint: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    illustration_key: Mapped[str] = mapped_column(String(64), nullable=False, server_default="star")
    stroke_guides_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    difficulty: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    language: Mapped[str] = mapped_column(String(16), nullable=False, server_default="both")
    class_min: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    class_max: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="12")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")


class FunStudentTracingProgress(Base):
    """Per-student completion and genuine coverage metrics for Trace with Dino."""

    __tablename__ = "fun_student_tracing_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "item_code", name="uq_fun_student_trace_item"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    attempts_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    best_coverage: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    coins_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class FunStory(Base):
    """Bilingual illustrated storybooks for Dino Storytelling."""

    __tablename__ = "fun_stories"
    __table_args__ = (
        CheckConstraint("class_min >= 1 AND class_min <= 12", name="fun_story_cls_min_range"),
        CheckConstraint("class_max >= 1 AND class_max <= 12", name="fun_story_cls_max_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title_en: Mapped[str] = mapped_column(String(160), nullable=False)
    title_ta: Mapped[str] = mapped_column(String(200), nullable=False)
    cover_key: Mapped[str] = mapped_column(String(64), nullable=False, server_default="kind_dino")
    cover_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, server_default="180")
    subtitles_vtt: Mapped[str | None] = mapped_column(Text, nullable=True)
    moral_en: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    moral_ta: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    language_mode: Mapped[str] = mapped_column(String(16), nullable=False, server_default="both")
    class_min: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    class_max: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="12")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FunStoryPage(Base):
    """Individual illustrated pages within a Dino Storybook."""

    __tablename__ = "fun_story_pages"
    __table_args__ = (
        UniqueConstraint("story_id", "page_number", name="uq_fun_story_page_num"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    story_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("fun_stories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    page_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    text_en: Mapped[str] = mapped_column(Text, nullable=False)
    text_ta: Mapped[str] = mapped_column(Text, nullable=False)
    illustration_key: Mapped[str] = mapped_column(String(64), nullable=False, server_default="forest_scene")
    illustration_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    audio_en_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    audio_ta_url: Mapped[str | None] = mapped_column(String(500), nullable=True)


class FunStoryQuizQuestion(Base):
    """Story comprehension quiz questions shown after reading a story."""

    __tablename__ = "fun_story_quiz_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    story_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("fun_stories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    question_en: Mapped[str] = mapped_column(Text, nullable=False)
    question_ta: Mapped[str] = mapped_column(Text, nullable=False)
    options_en_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, server_default="[]")
    options_ta_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, server_default="[]")
    correct_index: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    explanation_en: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    explanation_ta: Mapped[str] = mapped_column(Text, nullable=False, server_default="")


class FunStudentStoryProgress(Base):
    """Per-student story reading and comprehension quiz completion records."""

    __tablename__ = "fun_student_story_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "story_id", name="uq_fun_student_story"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    story_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("fun_stories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    last_page_number: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    read_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    quiz_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    quiz_score_percent: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    coins_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class FunRhyme(Base):
    """Educational rhymes in English & Tamil with real audio URL and timed lyrics."""

    __tablename__ = "fun_rhymes"
    __table_args__ = (
        CheckConstraint("class_min >= 1 AND class_min <= 12", name="fun_rhyme_cls_min_range"),
        CheckConstraint("class_max >= 1 AND class_max <= 12", name="fun_rhyme_cls_max_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, server_default="en", index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    tamil_title: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    illustration_key: Mapped[str] = mapped_column(String(64), nullable=False, server_default="abc_song")
    illustration_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    audio_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    has_vocal_track: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, server_default="30.0")
    lyrics_timed_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, server_default="[]")
    class_min: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="1")
    class_max: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="12")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FunStudentRhymeProgress(Base):
    """Per-student listening & sing-along progress for Dino Rhymes."""

    __tablename__ = "fun_student_rhyme_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "rhyme_id", name="uq_fun_student_rhyme"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rhyme_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("fun_rhymes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    listened_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    sing_along_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    play_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    coins_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class FunStudentLessonProgress(Base):
    """Tracks completed step-by-step Learn-to-Draw lessons cleanly without duplicate rewards."""

    __tablename__ = "fun_student_lesson_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "template_code", name="uq_fun_student_draw_lesson"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    coins_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class FunStudentDrawingProgress(Base):
    """Tracks round-by-round Drawing & Colouring completion, best score, coverage, and once-only rewards."""

    __tablename__ = "fun_student_drawing_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "template_code", name="uq_fun_student_draw_round"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    best_score: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    interior_coverage_pct: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    outside_spill_ratio: Mapped[float] = mapped_column(Float, nullable=False, server_default="0.0")
    attempts_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    coins_awarded: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class FunMediaBlob(Base):
    """Persistent PostgreSQL binary backing for Admin-uploaded Fun Zone images, audio, and cartoon videos."""

    __tablename__ = "fun_media_blobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(160), nullable=False, unique=True, index=True)
    media_type: Mapped[str] = mapped_column(String(24), nullable=False, server_default="image")
    content_type: Mapped[str] = mapped_column(String(80), nullable=False, server_default="application/octet-stream")
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    file_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
