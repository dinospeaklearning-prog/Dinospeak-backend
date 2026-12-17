"""Unified idempotent seed initializer & reward-sync helper for Dino Fun Zone."""

from sqlalchemy.orm import Session

from app.services.fun_zone_seed_draw_trace import seed_draw_and_trace
from app.services.fun_zone_seed_stories_rhymes import seed_stories_and_rhymes


def ensure_fun_zone_seeded(db: Session) -> None:
    """Populate initial published Fun Zone templates, lessons, tracing items, stories, quizzes, and rhymes."""
    seed_draw_and_trace(db)
    seed_stories_and_rhymes(db)
    db.commit()
