"""add dino fun zone tables

Revision ID: a4b8e2f190c3
Revises: 7c91f4d2b118
Create Date: 2026-12-16 11:12:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "a4b8e2f190c3"
down_revision: Union[str, Sequence[str], None] = "7c91f4d2b118"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fun_drawing_templates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("mode", sa.String(length=24), server_default="colouring", nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("tamil_title", sa.String(length=160), server_default="", nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "svg_paths_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column("language", sa.String(length=16), server_default="both", nullable=False),
        sa.Column("class_min", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("class_max", sa.SmallInteger(), server_default="12", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="1", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("class_min >= 1 AND class_min <= 12", name="fun_draw_cls_min_range"),
        sa.CheckConstraint("class_max >= 1 AND class_max <= 12", name="fun_draw_cls_max_range"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fun_drawing_templates_category", "fun_drawing_templates", ["category"])
    op.create_index("ix_fun_drawing_templates_code", "fun_drawing_templates", ["code"], unique=True)
    op.create_index("ix_fun_drawing_templates_mode", "fun_drawing_templates", ["mode"])

    op.create_table(
        "fun_student_artworks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("mode", sa.String(length=24), server_default="free", nullable=False),
        sa.Column("template_code", sa.String(length=80), nullable=True),
        sa.Column("canvas_data", sa.Text(), nullable=False),
        sa.Column("thumbnail_url", sa.Text(), nullable=False),
        sa.Column("xp_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("coins_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fun_student_artworks_student_id", "fun_student_artworks", ["student_id"])

    op.create_table(
        "fun_tracing_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=64), nullable=False),
        sa.Column("word_hint", sa.String(length=140), server_default="", nullable=False),
        sa.Column("tamil_hint", sa.String(length=160), server_default="", nullable=False),
        sa.Column("illustration_key", sa.String(length=64), server_default="star", nullable=False),
        sa.Column(
            "stroke_guides_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column("difficulty", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("language", sa.String(length=16), server_default="both", nullable=False),
        sa.Column("class_min", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("class_max", sa.SmallInteger(), server_default="12", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="1", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default="true", nullable=False),
        sa.CheckConstraint("class_min >= 1 AND class_min <= 12", name="fun_trace_cls_min_range"),
        sa.CheckConstraint("class_max >= 1 AND class_max <= 12", name="fun_trace_cls_max_range"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fun_tracing_items_category", "fun_tracing_items", ["category"])
    op.create_index("ix_fun_tracing_items_code", "fun_tracing_items", ["code"], unique=True)

    op.create_table(
        "fun_student_tracing_progress",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("item_code", sa.String(length=80), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("completed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("attempts_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("best_coverage", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("xp_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("coins_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "item_code", name="uq_fun_student_trace_item"),
    )
    op.create_index("ix_fun_student_tracing_progress_category", "fun_student_tracing_progress", ["category"])
    op.create_index("ix_fun_student_tracing_progress_item_code", "fun_student_tracing_progress", ["item_code"])
    op.create_index("ix_fun_student_tracing_progress_student_id", "fun_student_tracing_progress", ["student_id"])

    op.create_table(
        "fun_stories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("title_en", sa.String(length=160), nullable=False),
        sa.Column("title_ta", sa.String(length=200), nullable=False),
        sa.Column("cover_key", sa.String(length=64), server_default="kind_dino", nullable=False),
        sa.Column("cover_image_url", sa.String(length=500), nullable=True),
        sa.Column("moral_en", sa.Text(), server_default="", nullable=False),
        sa.Column("moral_ta", sa.Text(), server_default="", nullable=False),
        sa.Column("language_mode", sa.String(length=16), server_default="both", nullable=False),
        sa.Column("class_min", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("class_max", sa.SmallInteger(), server_default="12", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="1", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("class_min >= 1 AND class_min <= 12", name="fun_story_cls_min_range"),
        sa.CheckConstraint("class_max >= 1 AND class_max <= 12", name="fun_story_cls_max_range"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fun_stories_category", "fun_stories", ["category"])
    op.create_index("ix_fun_stories_code", "fun_stories", ["code"], unique=True)

    op.create_table(
        "fun_story_pages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("story_id", sa.Integer(), nullable=False),
        sa.Column("page_number", sa.SmallInteger(), nullable=False),
        sa.Column("text_en", sa.Text(), nullable=False),
        sa.Column("text_ta", sa.Text(), nullable=False),
        sa.Column("illustration_key", sa.String(length=64), server_default="forest_scene", nullable=False),
        sa.Column("illustration_image_url", sa.String(length=500), nullable=True),
        sa.Column("audio_en_url", sa.String(length=500), nullable=True),
        sa.Column("audio_ta_url", sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(["story_id"], ["fun_stories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("story_id", "page_number", name="uq_fun_story_page_num"),
    )
    op.create_index("ix_fun_story_pages_story_id", "fun_story_pages", ["story_id"])

    op.create_table(
        "fun_story_quiz_questions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("story_id", sa.Integer(), nullable=False),
        sa.Column("question_order", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("question_en", sa.Text(), nullable=False),
        sa.Column("question_ta", sa.Text(), nullable=False),
        sa.Column(
            "options_en_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
        sa.Column(
            "options_ta_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
        sa.Column("correct_index", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("explanation_en", sa.Text(), server_default="", nullable=False),
        sa.Column("explanation_ta", sa.Text(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["story_id"], ["fun_stories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fun_story_quiz_questions_story_id", "fun_story_quiz_questions", ["story_id"])

    op.create_table(
        "fun_student_story_progress",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("story_id", sa.Integer(), nullable=False),
        sa.Column("last_page_number", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("read_completed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("quiz_completed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("quiz_score_percent", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("xp_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("coins_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["story_id"], ["fun_stories.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "story_id", name="uq_fun_student_story"),
    )
    op.create_index("ix_fun_student_story_progress_story_id", "fun_student_story_progress", ["story_id"])
    op.create_index("ix_fun_student_story_progress_student_id", "fun_student_story_progress", ["student_id"])

    op.create_table(
        "fun_rhymes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("language", sa.String(length=16), server_default="en", nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("tamil_title", sa.String(length=200), server_default="", nullable=False),
        sa.Column("illustration_key", sa.String(length=64), server_default="abc_song", nullable=False),
        sa.Column("illustration_image_url", sa.String(length=500), nullable=True),
        sa.Column("audio_url", sa.String(length=500), nullable=True),
        sa.Column("has_vocal_track", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("duration_seconds", sa.Float(), server_default="30.0", nullable=False),
        sa.Column(
            "lyrics_timed_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
        sa.Column("class_min", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("class_max", sa.SmallInteger(), server_default="12", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="1", nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("class_min >= 1 AND class_min <= 12", name="fun_rhyme_cls_min_range"),
        sa.CheckConstraint("class_max >= 1 AND class_max <= 12", name="fun_rhyme_cls_max_range"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fun_rhymes_category", "fun_rhymes", ["category"])
    op.create_index("ix_fun_rhymes_code", "fun_rhymes", ["code"], unique=True)
    op.create_index("ix_fun_rhymes_language", "fun_rhymes", ["language"])

    op.create_table(
        "fun_student_rhyme_progress",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("rhyme_id", sa.Integer(), nullable=False),
        sa.Column("listened_completed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("sing_along_completed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("play_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("xp_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("coins_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["rhyme_id"], ["fun_rhymes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "rhyme_id", name="uq_fun_student_rhyme"),
    )
    op.create_index("ix_fun_student_rhyme_progress_rhyme_id", "fun_student_rhyme_progress", ["rhyme_id"])
    op.create_index("ix_fun_student_rhyme_progress_student_id", "fun_student_rhyme_progress", ["student_id"])

    op.create_table(
        "fun_student_lesson_progress",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("template_code", sa.String(length=80), nullable=False),
        sa.Column("completed", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("xp_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("coins_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "template_code", name="uq_fun_student_draw_lesson"),
    )
    op.create_index("ix_fun_student_lesson_progress_student_id", "fun_student_lesson_progress", ["student_id"])
    op.create_index("ix_fun_student_lesson_progress_template_code", "fun_student_lesson_progress", ["template_code"])


def downgrade() -> None:
    op.drop_table("fun_student_lesson_progress")
    op.drop_table("fun_student_rhyme_progress")
    op.drop_table("fun_rhymes")
    op.drop_table("fun_student_story_progress")
    op.drop_table("fun_story_quiz_questions")
    op.drop_table("fun_story_pages")
    op.drop_table("fun_stories")
    op.drop_table("fun_student_tracing_progress")
    op.drop_table("fun_tracing_items")
    op.drop_table("fun_student_artworks")
    op.drop_table("fun_drawing_templates")
