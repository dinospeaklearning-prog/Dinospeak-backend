from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_rate_limit
from app.core.security import require_student
from app.db.session import get_db
from app.models.speaking import SpeakingAttempt, SpeakingConversationMessage
from app.schemas.speaking import (
    ConversationHistoryResponse,
    ConversationMessageOut,
    ConversationScenarioOut,
    ConversationTurnRequest,
    ConversationTurnResponse,
    ListeningExerciseOut,
    ListeningSubmitRequest,
    ListeningSubmitResponse,
    PronunciationEvaluateRequest,
    PronunciationEvaluateResponse,
    PronunciationPromptOut,
    SpeakingAttemptOut,
    SpeakingOverviewResponse,
)
from app.services.speaking_ai import (
    CONVERSATION_SCENARIOS,
    LISTENING_EXERCISES,
    PRONUNCIATION_PROMPTS,
    evaluate_listening_response,
    evaluate_pronunciation,
    evaluate_pronunciation_with_ai,
    generate_conversation_turn,
    get_listening_for_class,
    get_prompts_for_class,
    get_scenarios_for_class,
)

router = APIRouter(prefix="/student/speaking", tags=["student-speaking"])

PROMPTS_BY_ID = {p.id: p for p in PRONUNCIATION_PROMPTS}
LISTENING_BY_ID = {e.id: e for e in LISTENING_EXERCISES}
SCENARIOS_BY_ID = {s.id: s for s in CONVERSATION_SCENARIOS}


def _student_ctx(student: dict[str, Any]) -> tuple[int, int, str]:
    return (
        int(student["student_id"]),
        int(student["class_level"]),
        str(student.get("name", "Student")),
    )


@router.get("/overview", response_model=SpeakingOverviewResponse)
def get_speaking_overview(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> SpeakingOverviewResponse:
    student_id, class_level, student_name = _student_ctx(student)

    stats = db.execute(
        select(
            func.count(SpeakingAttempt.id),
            func.coalesce(func.avg(SpeakingAttempt.accuracy_score), 0),
            func.coalesce(func.sum(SpeakingAttempt.stars_earned), 0),
        ).where(SpeakingAttempt.student_id == student_id)
    ).one()

    recent_rows = db.execute(
        select(SpeakingAttempt)
        .where(SpeakingAttempt.student_id == student_id)
        .order_by(SpeakingAttempt.created_at.desc(), SpeakingAttempt.id.desc())
        .limit(12)
    ).scalars().all()

    return SpeakingOverviewResponse(
        student_name=student_name,
        class_level=class_level,
        class_label=f"Class {class_level}",
        total_sessions=int(stats[0]),
        average_score=round(float(stats[1])),
        total_stars=int(stats[2]),
        pronunciation_prompts=[
            PronunciationPromptOut(
                id=p.id,
                title=p.title,
                target_text=p.target_text,
                phonetic_tip=p.phonetic_tip,
                grade_band=p.grade_band,
            )
            for p in get_prompts_for_class(class_level)
        ],
        listening_exercises=[
            ListeningExerciseOut(
                id=e.id,
                title=e.title,
                audio_story=e.audio_story,
                question=e.question,
                options=list(e.options),
                grade_band=e.grade_band,
            )
            for e in get_listening_for_class(class_level)
        ],
        conversation_scenarios=[
            ConversationScenarioOut(
                id=s.id,
                title=s.title,
                description=s.description,
                opening_message=s.opening_message,
            )
            for s in get_scenarios_for_class(class_level)
        ],
        recent_attempts=[
            SpeakingAttemptOut(
                id=row.id,
                activity_type=row.activity_type,
                prompt_title=row.prompt_title,
                target_text=row.target_text,
                spoken_text=row.spoken_text,
                input_mode=row.input_mode,
                accuracy_score=row.accuracy_score,
                stars_earned=row.stars_earned,
                feedback=row.feedback,
                created_at=row.created_at,
            )
            for row in recent_rows
        ],
    )


@router.post(
    "/pronunciation/evaluate",
    response_model=PronunciationEvaluateResponse,
    dependencies=[Depends(enforce_rate_limit("student_ai_pronunciation", limit_override=20))],
)
def evaluate_student_pronunciation(
    payload: PronunciationEvaluateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    student: dict[str, Any] = Depends(require_student),
) -> PronunciationEvaluateResponse:
    student_id, class_level, _ = _student_ctx(student)
    prompt = PROMPTS_BY_ID.get(payload.prompt_id)
    if prompt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pronunciation prompt not found.",
        )

    result, speaking_engine = evaluate_pronunciation_with_ai(
        prompt.target_text,
        payload.spoken_text,
        class_level=class_level,
        settings=settings,
    )
    attempt = SpeakingAttempt(
        student_id=student_id,
        class_level=class_level,
        activity_type="pronunciation",
        prompt_title=prompt.title,
        target_text=prompt.target_text,
        spoken_text=" ".join(payload.spoken_text.strip().split()),
        input_mode=payload.input_mode,
        accuracy_score=result["accuracy_score"],
        stars_earned=result["stars_earned"],
        feedback=result["feedback"],
        details={
            "matched_words": result["matched_words"],
            "words_to_practice": result["words_to_practice"],
            "engine": speaking_engine,
        },
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return PronunciationEvaluateResponse(
        attempt_id=attempt.id,
        prompt_id=prompt.id,
        target_text=prompt.target_text,
        spoken_text=attempt.spoken_text,
        accuracy_score=attempt.accuracy_score,
        stars_earned=attempt.stars_earned,
        matched_words=result["matched_words"],
        words_to_practice=result["words_to_practice"],
        feedback=attempt.feedback,
    )


@router.post("/listening/submit", response_model=ListeningSubmitResponse)
def submit_listening_exercise(
    payload: ListeningSubmitRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> ListeningSubmitResponse:
    student_id, class_level, _ = _student_ctx(student)
    exercise = LISTENING_BY_ID.get(payload.exercise_id)
    if exercise is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Listening exercise not found.",
        )

    if payload.selected_option_index is None and not (
        payload.spoken_answer and payload.spoken_answer.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Select an option or provide a spoken/typed answer.",
        )

    result = evaluate_listening_response(
        exercise,
        selected_option_index=payload.selected_option_index,
        spoken_or_typed_answer=payload.spoken_answer,
    )
    attempt = SpeakingAttempt(
        student_id=student_id,
        class_level=class_level,
        activity_type="listening",
        prompt_title=exercise.title,
        target_text=exercise.question,
        spoken_text=result["spoken_summary"],
        input_mode=payload.input_mode,
        accuracy_score=result["accuracy_score"],
        stars_earned=result["stars_earned"],
        feedback=result["feedback"],
        details={"is_correct": result["is_correct"]},
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return ListeningSubmitResponse(
        attempt_id=attempt.id,
        exercise_id=exercise.id,
        is_correct=result["is_correct"],
        correct_option_index=exercise.correct_option_index,
        accuracy_score=attempt.accuracy_score,
        stars_earned=attempt.stars_earned,
        feedback=attempt.feedback,
    )


@router.get("/conversation/{scenario_id}", response_model=ConversationHistoryResponse)
def get_conversation_history(
    scenario_id: str,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> ConversationHistoryResponse:
    student_id, _, _ = _student_ctx(student)
    scenario = SCENARIOS_BY_ID.get(scenario_id)
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation scenario not found.",
        )

    messages = db.execute(
        select(SpeakingConversationMessage)
        .where(
            SpeakingConversationMessage.student_id == student_id,
            SpeakingConversationMessage.scenario_id == scenario.id,
        )
        .order_by(SpeakingConversationMessage.id.asc())
    ).scalars().all()

    if not messages:
        opener = SpeakingConversationMessage(
            student_id=student_id,
            scenario_id=scenario.id,
            role="assistant",
            message_text=scenario.opening_message,
            correction_tip=None,
        )
        db.add(opener)
        db.commit()
        db.refresh(opener)
        messages = [opener]

    return ConversationHistoryResponse(
        scenario=ConversationScenarioOut(
            id=scenario.id,
            title=scenario.title,
            description=scenario.description,
            opening_message=scenario.opening_message,
        ),
        messages=[
            ConversationMessageOut(
                id=m.id,
                role=m.role,
                message_text=m.message_text,
                correction_tip=m.correction_tip,
                created_at=m.created_at,
            )
            for m in messages
        ],
    )


@router.post(
    "/conversation/turn",
    response_model=ConversationTurnResponse,
    dependencies=[Depends(enforce_rate_limit("student_ai_tutor", limit_override=20))],
)
def post_conversation_turn(
    payload: ConversationTurnRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> ConversationTurnResponse:
    student_id, class_level, _ = _student_ctx(student)
    scenario = SCENARIOS_BY_ID.get(payload.scenario_id)
    if scenario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation scenario not found.",
        )

    cleaned_input = " ".join(payload.message_text.strip().split())
    if not cleaned_input:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Please speak or type a message first.",
        )

    existing = db.execute(
        select(SpeakingConversationMessage)
        .where(
            SpeakingConversationMessage.student_id == student_id,
            SpeakingConversationMessage.scenario_id == scenario.id,
        )
        .order_by(SpeakingConversationMessage.id.asc())
    ).scalars().all()

    if not existing:
        opener = SpeakingConversationMessage(
            student_id=student_id,
            scenario_id=scenario.id,
            role="assistant",
            message_text=scenario.opening_message,
            correction_tip=None,
        )
        db.add(opener)
        db.flush()
        existing = [opener]

    turn_index = sum(1 for m in existing if m.role == "student")
    history_dicts = [{"role": m.role, "text": m.message_text} for m in existing]

    ai_turn, engine = generate_conversation_turn(
        scenario=scenario,
        student_message=cleaned_input,
        turn_index=turn_index,
        class_level=class_level,
        recent_history=history_dicts,
        settings=settings,
    )

    student_msg = SpeakingConversationMessage(
        student_id=student_id,
        scenario_id=scenario.id,
        role="student",
        message_text=cleaned_input,
        correction_tip=None,
    )
    dino_msg = SpeakingConversationMessage(
        student_id=student_id,
        scenario_id=scenario.id,
        role="assistant",
        message_text=ai_turn.dino_reply,
        correction_tip=ai_turn.gentle_tip,
    )
    stars = 3 if ai_turn.clarity_score >= 85 else (2 if ai_turn.clarity_score >= 60 else 1)
    attempt = SpeakingAttempt(
        student_id=student_id,
        class_level=class_level,
        activity_type="conversation",
        prompt_title=scenario.title,
        target_text=scenario.opening_message,
        spoken_text=cleaned_input,
        input_mode=payload.input_mode,
        accuracy_score=ai_turn.clarity_score,
        stars_earned=stars,
        feedback=ai_turn.gentle_tip,
        details={"engine": engine},
    )

    db.add(student_msg)
    db.add(dino_msg)
    db.add(attempt)
    db.commit()
    db.refresh(student_msg)
    db.refresh(dino_msg)

    return ConversationTurnResponse(
        engine=engine,
        clarity_score=ai_turn.clarity_score,
        stars_earned=stars,
        student_message=ConversationMessageOut(
            id=student_msg.id,
            role=student_msg.role,
            message_text=student_msg.message_text,
            correction_tip=None,
            created_at=student_msg.created_at,
        ),
        dino_message=ConversationMessageOut(
            id=dino_msg.id,
            role=dino_msg.role,
            message_text=dino_msg.message_text,
            correction_tip=dino_msg.correction_tip,
            created_at=dino_msg.created_at,
        ),
    )


@router.delete("/conversation/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def reset_conversation_history(
    scenario_id: str,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> None:
    student_id, _, _ = _student_ctx(student)
    db.execute(
        delete(SpeakingConversationMessage).where(
            SpeakingConversationMessage.student_id == student_id,
            SpeakingConversationMessage.scenario_id == scenario_id,
        )
    )
    db.commit()
