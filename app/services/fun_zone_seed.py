"""Unified idempotent seed initializer & reward-sync helper for Dino Fun Zone."""

from sqlalchemy.orm import Session

from app.services.fun_zone_seed_draw_trace import seed_draw_and_trace
from app.services.fun_zone_seed_youtube import seed_youtube_fun_zone


def ensure_fun_zone_seeded(db: Session) -> None:
    """Populate initial published Fun Zone templates, tracing items, and YouTube stories/rhymes."""
    seed_draw_and_trace(db)
    seed_youtube_fun_zone(db)
    db.commit()
