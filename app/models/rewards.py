from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Reward(Base):
    """Catalog of gamified badges and DinoSpeak achievement rewards."""

    __tablename__ = "rewards"
    __table_args__ = (
        CheckConstraint("points_value >= 0", name="rewards_points_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False, default="games")
    points_value: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    badge_icon_key: Mapped[str] = mapped_column(String(48), nullable=False, default="trophy")
    color_tone: Mapped[str] = mapped_column(String(24), nullable=False, default="amber")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    student_awards: Mapped[list["StudentReward"]] = relationship(
        back_populates="reward", cascade="all, delete-orphan"
    )


class StudentReward(Base):
    """Rewards and achievement badges unlocked by each student."""

    __tablename__ = "student_rewards"
    __table_args__ = (
        UniqueConstraint("student_id", "reward_id", name="uq_student_rewards_student_reward"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reward_id: Mapped[int] = mapped_column(
        ForeignKey("rewards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    earned_via: Mapped[str] = mapped_column(String(48), nullable=False, default="games")
    awarded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    reward: Mapped[Reward] = relationship(back_populates="student_awards")


class GameAttempt(Base):
    """Recorded interactive educational English game session and score."""

    __tablename__ = "game_attempts"
    __table_args__ = (
        CheckConstraint("class_level >= 1 AND class_level <= 12", name="game_class_level_range"),
        CheckConstraint("score_percent >= 0 AND score_percent <= 100", name="game_score_range"),
        CheckConstraint("stars_earned >= 1 AND stars_earned <= 3", name="game_stars_range"),
        CheckConstraint("points_earned >= 0", name="game_points_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    game_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    challenge_id: Mapped[str] = mapped_column(String(64), nullable=False)
    challenge_title: Mapped[str] = mapped_column(String(160), nullable=False)
    score_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_count: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    total_count: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    points_earned: Mapped[int] = mapped_column(Integer, nullable=False)
    stars_earned: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class StudentProgress(Base):
    """Unified progress milestones tracked across learning quizzes, speaking, and games."""

    __tablename__ = "student_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "activity_key", name="uq_student_progress_student_activity"),
        CheckConstraint(
            "best_score_percent >= 0 AND best_score_percent <= 100",
            name="progress_score_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_key: Mapped[str] = mapped_column(String(64), nullable=False)
    activity_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="in_progress")
    best_score_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempts_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class DinoAccessory(Base):
    """Collectible & equippable Dino mascot accessories managed by Admin and sold in Dino Shop."""

    __tablename__ = "dino_accessories"
    __table_args__ = (
        CheckConstraint("price_coins >= 0", name="dino_accessory_price_non_neg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="hat", index=True)
    icon_emoji: Mapped[str] = mapped_column(String(16), nullable=False, default="🧢")
    visual_key: Mapped[str] = mapped_column(String(48), nullable=False, default="hat_explorer")
    color_hex: Mapped[str] = mapped_column(String(16), nullable=False, default="#10B981")
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    fit_config: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}", default=dict)
    price_coins: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0", default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class StudentShopItem(Base):
    """Collectible & equippable Dino Shop items purchased using earned Dino Coins."""

    __tablename__ = "student_shop_items"
    __table_args__ = (
        UniqueConstraint("student_id", "item_code", name="uq_student_shop_student_item"),
        CheckConstraint("coins_spent >= 0", name="shop_coins_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_code: Mapped[str] = mapped_column(String(48), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, server_default="accessory", default="accessory")
    is_equipped: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false", default=False)
    coins_spent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    purchased_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
