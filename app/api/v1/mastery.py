"""API endpoints for Live Quiz Mastery Stars, Trophy Room, Quiz Journey & Milestone Celebration."""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_student
from app.db.session import get_db
from app.models.mastery import StudentTrophyMilestone
from app.models.student import Student
from app.schemas.mastery import (
    QuizMasteryResultOut,
    QuizJourneyResponse,
    TrophyRoomResponse,
)
from app.services.mastery_service import (
    build_quiz_journey_response,
    build_trophy_room_response,
    get_student_quiz_mastery_result,
)

router = APIRouter(prefix="/student/academy/mastery", tags=["student-mastery-trophies"])


@router.get("/trophy-room", response_model=TrophyRoomResponse)
def get_student_trophy_room(
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> TrophyRoomResponse:
    sid = int(student_claims["student_id"])
    stu = db.get(Student, sid)
    if stu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    res = build_trophy_room_response(db, stu)
    db.commit()
    return res


@router.get("/quiz-journey", response_model=QuizJourneyResponse)
def get_student_quiz_journey(
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> QuizJourneyResponse:
    sid = int(student_claims["student_id"])
    stu = db.get(Student, sid)
    if stu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    res = build_quiz_journey_response(db, stu)
    db.commit()
    return res


@router.get("/quizzes/{live_quiz_id}/result", response_model=QuizMasteryResultOut)
def get_live_quiz_mastery_result(
    live_quiz_id: int,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> QuizMasteryResultOut:
    sid = int(student_claims["student_id"])
    stu = db.get(Student, sid)
    if stu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    lang = "ta" if getattr(stu, "language_mode", "en") == "ta" else "en"
    res = get_student_quiz_mastery_result(db, sid, live_quiz_id, lang=lang)
    if res is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Completed quiz result not found for this student.",
        )
    db.commit()
    return res


@router.post("/trophies/{milestone_code}/celebrate")
def mark_trophy_milestone_celebrated(
    milestone_code: str,
    db: Session = Depends(get_db),
    student_claims: dict[str, Any] = Depends(require_student),
) -> dict[str, Any]:
    sid = int(student_claims["student_id"])
    code = milestone_code.strip().upper()
    row = db.execute(
        select(StudentTrophyMilestone).where(
            StudentTrophyMilestone.student_id == sid,
            StudentTrophyMilestone.milestone_code == code,
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trophy milestone not unlocked.")
    if row.celebrated_at is None:
        row.celebrated_at = datetime.now(timezone.utc)
        db.commit()
    return {"ok": True, "milestone_code": code, "celebrated_at": row.celebrated_at.isoformat()}
