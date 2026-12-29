from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import require_student
from app.db.session import get_db
from app.schemas.adventure import (
    AdventureBadgesResponse,
    AdventureMapResponse,
    AdventurePlayRoundResponse,
    AdventureSaveProgressRequest,
    AdventureSubmitRequest,
    AdventureSubmitResponse,
)
from app.services.adventure_service import (
    get_student_adventure_map,
    get_student_badges_showcase,
    get_student_round_detail,
    save_student_round_progress,
    submit_student_round,
)

router = APIRouter(prefix="/student/adventure", tags=["student-adventure"])

MEDIA_MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
}


def _student_ctx(student: dict[str, Any]) -> tuple[int, int, str]:
    return (
        int(student["student_id"]),
        int(student["class_level"]),
        str(student.get("name", "Student")),
    )


@router.get("/map", response_model=AdventureMapResponse)
def get_adventure_map(
    scope: str = Query(default="full", pattern="^(initial|full)$"),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AdventureMapResponse:
    student_id, class_level, student_name = _student_ctx(student)
    return get_student_adventure_map(
        db,
        student_id=student_id,
        student_name=student_name,
        class_level=class_level,
        scope=scope,
    )


@router.get("/badges", response_model=AdventureBadgesResponse)
def get_adventure_badges(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AdventureBadgesResponse:
    student_id, class_level, student_name = _student_ctx(student)
    return get_student_badges_showcase(
        db,
        student_id=student_id,
        student_name=student_name,
        class_level=class_level,
    )


@router.get("/rounds/{round_number}", response_model=AdventurePlayRoundResponse)
def get_adventure_round(
    round_number: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AdventurePlayRoundResponse:
    student_id, class_level, _ = _student_ctx(student)
    try:
        return get_student_round_detail(
            db,
            student_id=student_id,
            class_level=class_level,
            round_number=round_number,
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Adventure Round {round_number} not found.",
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))


@router.post("/rounds/{round_number}/save-progress")
def save_round_progress(
    round_number: int,
    payload: AdventureSaveProgressRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> dict[str, Any]:
    student_id, _, _ = _student_ctx(student)
    try:
        return save_student_round_progress(
            db,
            student_id=student_id,
            round_number=round_number,
            current_index=payload.current_index,
            answers=payload.answers,
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Adventure Round {round_number} not found.",
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))


@router.post("/rounds/{round_number}/submit", response_model=AdventureSubmitResponse)
def submit_round_answers(
    round_number: int,
    payload: AdventureSubmitRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> AdventureSubmitResponse:
    student_id, class_level, _ = _student_ctx(student)
    try:
        return submit_student_round(
            db,
            student_id=student_id,
            class_level=class_level,
            round_number=round_number,
            payload=payload,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        msg = str(exc)
        code = status.HTTP_404_NOT_FOUND if msg == "NOT_FOUND" else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=f"Round {round_number} error: {msg}")


@router.get("/media/{filename}")
def get_adventure_media(
    filename: str,
    settings: Settings = Depends(get_settings),
    _: dict[str, Any] = Depends(require_student),
) -> Response:
    safe_name = Path(filename).name
    if safe_name != filename or ".." in filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid media filename.")
    media_dir = Path(settings.UPLOAD_DIR).parent / "adventure_media"
    target = media_dir / safe_name
    if not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found.")
    mime = MEDIA_MIME_BY_EXT.get(target.suffix.lower(), "application/octet-stream")
    return Response(content=target.read_bytes(), media_type=mime)
