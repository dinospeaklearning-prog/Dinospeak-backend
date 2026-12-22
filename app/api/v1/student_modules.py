from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import require_student
from app.db.session import get_db
from app.models.module_rounds import ModuleRound
from app.schemas.module_rounds import (
    AudioTranscribeResponse,
    ModuleAICoachRequest,
    ModuleAICoachResponse,
    ModuleRoundSubmitRequest,
    ModuleRoundSubmitResponse,
    PronunciationWordEvaluateRequest,
    PronunciationWordEvaluateResponse,
    SpeakingAnswerEvaluateRequest,
    SpeakingAnswerEvaluateResponse,
    StudentModuleRoundOut,
    StudentModulesOverviewResponse,
)
from app.services.module_rounds_catalog import MODULE_META_BY_KEY
from app.services.module_rounds_service import (
    evaluate_pronunciation_word,
    evaluate_speaking_exercise,
    get_student_modules_overview,
    grade_and_submit_module_round,
    list_student_rounds_for_module,
    run_module_ai_coach,
    transcribe_student_audio_bytes,
    warmup_student_stt_engine,
)

router = APIRouter(prefix="/student/modules", tags=["student-modules"])


def _student_ctx(student: dict[str, Any]) -> tuple[int, int, str]:
    return (
        int(student["student_id"]),
        int(student["class_level"]),
        str(student.get("name", "Student")),
    )


def _validate_module_key(module_key: str) -> str:
    if module_key not in MODULE_META_BY_KEY:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown learning module '{module_key}'.",
        )
    return module_key


@router.get("/stt-warmup")
def warmup_student_stt(
    _: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Pre-warms the free speech recognition engine in memory//tmp while student speaks."""
    return warmup_student_stt_engine(settings)


@router.post("/transcribe-audio", response_model=AudioTranscribeResponse)
async def transcribe_student_speech_audio(
    file: UploadFile = File(...),
    _: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> AudioTranscribeResponse:
    """Ephemeral in-memory student speech transcription fallback (audio never persisted to disk or DB)."""
    raw = await file.read()
    if len(raw) > 4 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Audio recording exceeds 4 MB limit.",
        )
    return transcribe_student_audio_bytes(
        audio_bytes=raw,
        mime_type=file.content_type or "audio/webm",
        settings=settings,
    )


@router.post("/speaking/evaluate-answer", response_model=SpeakingAnswerEvaluateResponse)
def evaluate_speaking_exercise_answer(
    payload: SpeakingAnswerEvaluateRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> SpeakingAnswerEvaluateResponse:
    student_id, class_level, _ = _student_ctx(student)
    return evaluate_speaking_exercise(
        db=db,
        student_id=student_id,
        class_level=class_level,
        payload=payload,
        settings=settings,
    )


@router.post("/pronunciation/evaluate-word", response_model=PronunciationWordEvaluateResponse)
def evaluate_pronunciation_exercise_word(
    payload: PronunciationWordEvaluateRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> PronunciationWordEvaluateResponse:
    student_id, class_level, _ = _student_ctx(student)
    return evaluate_pronunciation_word(
        db=db,
        student_id=student_id,
        class_level=class_level,
        payload=payload,
        settings=settings,
    )


@router.post("/{module_key}/ai-coach", response_model=ModuleAICoachResponse)
def invoke_module_ai_coach(
    module_key: str,
    payload: ModuleAICoachRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> ModuleAICoachResponse:
    _validate_module_key(module_key)
    _, class_level, _ = _student_ctx(student)
    return run_module_ai_coach(
        db=db,
        class_level=class_level,
        module_key=module_key,
        payload=payload,
        settings=settings,
    )


@router.get("/overview", response_model=StudentModulesOverviewResponse)
def get_modules_overview(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentModulesOverviewResponse:
    student_id, class_level, student_name = _student_ctx(student)
    return get_student_modules_overview(db, student_id, class_level, student_name)


@router.get("/{module_key}/rounds", response_model=list[StudentModuleRoundOut])
def get_module_rounds_list(
    module_key: str,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> list[StudentModuleRoundOut]:
    _validate_module_key(module_key)
    student_id, class_level, _ = _student_ctx(student)
    return list_student_rounds_for_module(db, student_id, class_level, module_key)


@router.get("/{module_key}/rounds/{round_number}", response_model=StudentModuleRoundOut)
def get_module_round_detail(
    module_key: str,
    round_number: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentModuleRoundOut:
    _validate_module_key(module_key)
    student_id, class_level, _ = _student_ctx(student)
    rounds = list_student_rounds_for_module(db, student_id, class_level, module_key)
    target = next((r for r in rounds if r.round_number == round_number), None)
    if target is None:
        # Distinguish unpublished existing round vs completely unknown round
        exists_unpub = db.execute(
            select(ModuleRound.id).where(
                ModuleRound.module_key == module_key,
                ModuleRound.round_number == round_number,
                ModuleRound.class_scope.in_([0, class_level]),
            )
        ).first()
        if exists_unpub:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Round {round_number} in {module_key} is not published yet.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Round {round_number} not found in {module_key}.",
        )
    if target.status == "locked":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Complete Round {max(1, round_number - 1)} first to unlock Round {round_number}.",
        )
    return target


@router.post("/{module_key}/rounds/{round_number}/submit", response_model=ModuleRoundSubmitResponse)
def submit_module_round(
    module_key: str,
    round_number: int,
    payload: ModuleRoundSubmitRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> ModuleRoundSubmitResponse:
    _validate_module_key(module_key)
    student_id, class_level, _ = _student_ctx(student)
    try:
        return grade_and_submit_module_round(
            db=db,
            student_id=student_id,
            class_level=class_level,
            module_key=module_key,
            round_number=round_number,
            payload=payload,
            settings=settings,
        )
    except ValueError:
        exists_unpub = db.execute(
            select(ModuleRound.id).where(
                ModuleRound.module_key == module_key,
                ModuleRound.round_number == round_number,
                ModuleRound.class_scope.in_([0, class_level]),
            )
        ).first()
        if exists_unpub:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Round {round_number} is unpublished and cannot be submitted.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Round {round_number} not found in {module_key}.",
        )
    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Round {round_number} is locked. Complete previous rounds first.",
        )
