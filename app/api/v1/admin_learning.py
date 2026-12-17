from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.security import require_admin
from app.db.session import get_db
from app.models.learning import LearningTopic, TopicQuizQuestion
from app.models.study import Chapter, StudyMaterial, Subject
from app.schemas.learning import (
    AdminLearningTopicOut,
    AdminQuizQuestionOut,
    AdminTopicCreateResponse,
    LearningTopicCreateFromMaterial,
    LearningTopicCreateFromText,
    LearningTopicUpdate,
    PracticeQuestionOut,
)
from app.schemas.study import PublishToggleRequest
from app.services.learning_ai import generate_learning_topic_package

router = APIRouter(prefix="/admin/learning", tags=["admin-learning"])


def _topic_to_admin_out(
    topic: LearningTopic,
    subject: Subject,
    chapter: Chapter,
) -> AdminLearningTopicOut:
    return AdminLearningTopicOut(
        id=topic.id,
        class_level=topic.class_level,
        subject_id=topic.subject_id,
        subject_name=subject.name,
        chapter_id=topic.chapter_id,
        chapter_number=chapter.chapter_number,
        chapter_title=chapter.title,
        material_id=topic.material_id,
        topic_order=topic.topic_order,
        title=topic.title,
        explanation=topic.explanation,
        examples=list(topic.examples or []),
        practice_questions=[
            PracticeQuestionOut.model_validate(item)
            for item in (topic.practice_questions or [])
        ],
        source_type=topic.source_type,
        color_theme=topic.color_theme,  # type: ignore[arg-type]
        is_published=topic.is_published,
        quiz_questions=[
            AdminQuizQuestionOut(
                id=q.id,
                question_order=q.question_order,
                question_text=q.question_text,
                options=list(q.options or []),
                correct_option_index=q.correct_option_index,
                explanation=q.explanation,
            )
            for q in sorted(topic.quiz_questions, key=lambda item: item.question_order)
        ],
        created_at=topic.created_at,
        updated_at=topic.updated_at,
    )


def _persist_generated_topic(
    *,
    db: Session,
    class_level: int,
    subject: Subject,
    chapter: Chapter,
    material_id: int | None,
    source_type: str,
    topic_title: str,
    source_text: str,
    override_color: str | None,
    settings: Settings,
) -> tuple[AdminLearningTopicOut, str]:
    pkg, engine = generate_learning_topic_package(
        source_text=source_text,
        topic_title=topic_title,
        subject_name=subject.name,
        chapter_title=chapter.title,
        class_level=class_level,
        settings=settings,
    )

    max_order = db.execute(
        select(func.coalesce(func.max(LearningTopic.topic_order), 0)).where(
            LearningTopic.chapter_id == chapter.id
        )
    ).scalar_one()

    topic = LearningTopic(
        class_level=class_level,
        subject_id=subject.id,
        chapter_id=chapter.id,
        material_id=material_id,
        topic_order=int(max_order) + 1,
        title=pkg.title,
        explanation=pkg.explanation,
        examples=pkg.examples,
        practice_questions=[pq.model_dump() for pq in pkg.practice_questions],
        source_type=source_type,
        color_theme=override_color or pkg.color_theme,
        is_published=False,
    )
    db.add(topic)
    db.flush()

    for idx, q in enumerate(pkg.quiz_questions, start=1):
        db.add(
            TopicQuizQuestion(
                topic_id=topic.id,
                question_order=idx,
                question_text=q.question_text,
                options=q.options,
                correct_option_index=q.correct_option_index,
                explanation=q.explanation,
            )
        )

    db.commit()
    loaded = db.execute(
        select(LearningTopic)
        .options(selectinload(LearningTopic.quiz_questions))
        .where(LearningTopic.id == topic.id)
    ).scalar_one()
    return _topic_to_admin_out(loaded, subject, chapter), engine


@router.post(
    "/topics/from-text",
    response_model=AdminTopicCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_topic_from_text(
    payload: LearningTopicCreateFromText,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> AdminTopicCreateResponse:
    subject = db.get(Subject, payload.subject_id)
    if subject is None or subject.class_level != payload.class_level:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected subject does not belong to the chosen class.",
        )

    chapter = db.get(Chapter, payload.chapter_id)
    if chapter is None or chapter.subject_id != subject.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected chapter does not belong to the chosen subject.",
        )

    topic_out, engine = _persist_generated_topic(
        db=db,
        class_level=payload.class_level,
        subject=subject,
        chapter=chapter,
        material_id=None,
        source_type="text",
        topic_title=payload.title,
        source_text=payload.source_text,
        override_color=payload.color_theme,
        settings=settings,
    )
    return AdminTopicCreateResponse(engine=engine, topic=topic_out)


@router.post(
    "/topics/from-material",
    response_model=AdminTopicCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_topic_from_pdf_material(
    payload: LearningTopicCreateFromMaterial,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> AdminTopicCreateResponse:
    row = db.execute(
        select(StudyMaterial, Subject, Chapter)
        .join(Subject, StudyMaterial.subject_id == Subject.id)
        .join(Chapter, StudyMaterial.chapter_id == Chapter.id)
        .where(StudyMaterial.id == payload.material_id)
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded PDF material not found.",
        )

    material, subject, chapter = row
    if not (1 <= material.class_level <= 9):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Grades 1-9 learning topics only support materials from Classes 1 to 9.",
        )

    topic_out, engine = _persist_generated_topic(
        db=db,
        class_level=material.class_level,
        subject=subject,
        chapter=chapter,
        material_id=material.id,
        source_type="pdf",
        topic_title=payload.title or material.title,
        source_text=material.extracted_text,
        override_color=payload.color_theme,
        settings=settings,
    )
    return AdminTopicCreateResponse(engine=engine, topic=topic_out)


@router.get("/topics", response_model=list[AdminLearningTopicOut])
def list_admin_learning_topics(
    class_level: int | None = Query(default=None, ge=1, le=9),
    subject_id: int | None = Query(default=None, ge=1),
    chapter_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[AdminLearningTopicOut]:
    stmt = (
        select(LearningTopic, Subject, Chapter)
        .join(Subject, LearningTopic.subject_id == Subject.id)
        .join(Chapter, LearningTopic.chapter_id == Chapter.id)
        .options(selectinload(LearningTopic.quiz_questions))
    )
    if class_level is not None:
        stmt = stmt.where(LearningTopic.class_level == class_level)
    if subject_id is not None:
        stmt = stmt.where(LearningTopic.subject_id == subject_id)
    if chapter_id is not None:
        stmt = stmt.where(LearningTopic.chapter_id == chapter_id)

    stmt = stmt.order_by(
        LearningTopic.class_level.asc(),
        Subject.name.asc(),
        Chapter.chapter_number.asc(),
        LearningTopic.topic_order.asc(),
    )
    return [_topic_to_admin_out(t, s, c) for t, s, c in db.execute(stmt).all()]


@router.patch("/topics/{topic_id}", response_model=AdminLearningTopicOut)
def update_admin_learning_topic(
    topic_id: int,
    payload: LearningTopicUpdate,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminLearningTopicOut:
    row = db.execute(
        select(LearningTopic, Subject, Chapter)
        .join(Subject, LearningTopic.subject_id == Subject.id)
        .join(Chapter, LearningTopic.chapter_id == Chapter.id)
        .options(selectinload(LearningTopic.quiz_questions))
        .where(LearningTopic.id == topic_id)
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Learning topic not found."
        )

    topic, subject, chapter = row
    if payload.title is not None:
        topic.title = " ".join(payload.title.strip().split())
    if payload.explanation is not None:
        topic.explanation = payload.explanation.strip()
    if payload.examples is not None:
        topic.examples = [ex.strip() for ex in payload.examples if ex.strip()]
    if payload.practice_questions is not None:
        topic.practice_questions = [pq.model_dump() for pq in payload.practice_questions]
    if payload.color_theme is not None:
        topic.color_theme = payload.color_theme

    db.commit()
    db.refresh(topic)
    return _topic_to_admin_out(topic, subject, chapter)


@router.post("/topics/{topic_id}/publish", response_model=AdminLearningTopicOut)
def publish_learning_topic(
    topic_id: int,
    payload: PublishToggleRequest | None = None,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> AdminLearningTopicOut:
    row = db.execute(
        select(LearningTopic, Subject, Chapter)
        .join(Subject, LearningTopic.subject_id == Subject.id)
        .join(Chapter, LearningTopic.chapter_id == Chapter.id)
        .options(selectinload(LearningTopic.quiz_questions))
        .where(LearningTopic.id == topic_id)
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Learning topic not found."
        )

    topic, subject, chapter = row
    topic.is_published = True if payload is None else payload.publish
    db.commit()
    db.refresh(topic)
    return _topic_to_admin_out(topic, subject, chapter)


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_learning_topic(
    topic_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> None:
    topic = db.get(LearningTopic, topic_id)
    if topic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Learning topic not found."
        )
    db.delete(topic)
    db.commit()
