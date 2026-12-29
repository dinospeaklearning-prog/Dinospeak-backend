"""FastAPI router for DinoSpeak Verified Student Achievements & Social Status Sharing."""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import require_student
from app.db.session import get_db
from app.models.achievements import StudentAchievement
from app.models.student import Student
from app.schemas.achievements import (
    AchievementActionResponse,
    AchievementShareLogRequest,
    AchievementSyncResponse,
    StudentAchievementsResponse,
)
from app.services.achievement_service import (
    acknowledge_all_pending_celebrations,
    extract_first_name,
    serialize_achievement,
    sync_student_achievements,
)

router = APIRouter(prefix="/student/achievements", tags=["student-achievements"])


@router.get("", response_model=StudentAchievementsResponse)
def get_student_achievements(
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> StudentAchievementsResponse:
    sid = int(student_claims["student_id"])
    stu = db.get(Student, sid)
    if stu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    all_rows, _ = sync_student_achievements(db, sid, mark_historical_celebrated=True)
    serialized = [serialize_achievement(r) for r in all_rows]
    # Show at most 1 genuinely recent uncelebrated major achievement on passive fetch (never a historical stack)
    uncelebrated = [serialize_achievement(r) for r in all_rows if r.celebrated_at is None][:1]

    first_name = extract_first_name(stu.full_name)
    return StudentAchievementsResponse(
        privacy_default_name=first_name,
        privacy_first_name=first_name,
        total_count=len(serialized),
        uncelebrated_count=len(uncelebrated),
        achievements=serialized,
        uncelebrated_queue=uncelebrated,
    )


@router.post("/sync", response_model=AchievementSyncResponse)
def sync_student_achievements_endpoint(
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> AchievementSyncResponse:
    sid = int(student_claims["student_id"])
    all_rows, newly = sync_student_achievements(db, sid, mark_historical_celebrated=False)
    uncelebrated = [serialize_achievement(r) for r in all_rows if r.celebrated_at is None][:1]
    return AchievementSyncResponse(
        newly_unlocked_count=len(newly),
        newly_unlocked=[serialize_achievement(r) for r in newly],
        uncelebrated_queue=uncelebrated,
        total_count=len(all_rows),
    )


@router.post("/celebrate-all")
def acknowledge_all_celebrations_endpoint(
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> dict[str, Any]:
    sid = int(student_claims["student_id"])
    acknowledged = acknowledge_all_pending_celebrations(db, sid)
    return {"ok": True, "acknowledged_count": acknowledged}


@router.post("/{achievement_id}/celebrate", response_model=AchievementActionResponse)
def mark_achievement_celebrated(
    achievement_id: int,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> AchievementActionResponse:
    sid = int(student_claims["student_id"])
    row = db.get(StudentAchievement, achievement_id)
    if row is None or row.student_id != sid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Achievement not found.")
    if row.celebrated_at is None:
        row.celebrated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(row)
    return AchievementActionResponse(ok=True, achievement=serialize_achievement(row))


@router.post("/{achievement_id}/shared", response_model=AchievementActionResponse)
def record_achievement_shared(
    achievement_id: int,
    payload: AchievementShareLogRequest,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> AchievementActionResponse:
    """Log voluntary achievement share count; strictly NEVER modifies XP or Dino Coins."""
    sid = int(student_claims["student_id"])
    row = db.get(StudentAchievement, achievement_id)
    if row is None or row.student_id != sid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Achievement not found.")
    now = datetime.now(timezone.utc)
    row.shared_count = int(row.shared_count or 0) + 1
    row.last_shared_at = now
    if row.celebrated_at is None:
        row.celebrated_at = now
    meta = dict(row.metadata_json or {})
    meta["last_share_platform"] = payload.platform[:32]
    meta["last_name_mode"] = payload.name_mode[:24]
    row.metadata_json = meta
    db.commit()
    db.refresh(row)
    return AchievementActionResponse(ok=True, achievement=serialize_achievement(row))
