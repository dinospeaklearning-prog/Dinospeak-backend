from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import require_student
from app.db.session import get_db
from app.models.learning import LearningTopic, StudentQuizAttempt
from app.models.study import Chapter, Subject
from app.schemas.learning import (
    PracticeQuestionOut,
    QuizQuestionFeedbackOut,
    QuizSubmitRequest,
    QuizSubmitResponse,
    StudentChapterTopicsOut,
    StudentLearningDashboardResponse,
    StudentLearningTopicDetailOut,
    StudentQuizQuestionOut,
    StudentSubjectCardOut,
    StudentTopicSummaryOut,
)
from app.services.ai_notes import COLOR_CYCLE

router = APIRouter(prefix="/student/learning", tags=["student-learning"])


def _require_grades_1_to_9(student: dict[str, Any]) -> tuple[int, int, str]:
    student_class = int(student["class_level"])
    student_id = int(student["student_id"])
    student_name = str(student.get("name", "Explorer"))
    if not (1 <= student_class <= 9):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Grades 1-9 Learning Explorer is for Classes 1 to 9. "
                f"Class {student_class} uses the AI Study Notes portal."
            ),
        )
    return student_id, student_class, student_name


@router.get("/dashboard", response_model=StudentLearningDashboardResponse)
def get_student_learning_dashboard(
    class_level: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentLearningDashboardResponse:
    student_id, student_class, student_name = _require_grades_1_to_9(student)
    if class_level is not None and class_level != student_class:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: you can only view lessons for Class {student_class}.",
        )

    rows = db.execute(
        select(LearningTopic, Subject, Chapter)
        .join(Subject, LearningTopic.subject_id == Subject.id)
        .join(Chapter, LearningTopic.chapter_id == Chapter.id)
        .options(selectinload(LearningTopic.quiz_questions))
        .where(
            LearningTopic.class_level == student_class,
            LearningTopic.is_published.is_(True),
        )
        .order_by(
            Subject.name.asc(),
            Chapter.chapter_number.asc(),
            LearningTopic.topic_order.asc(),
        )
    ).all()

    attempt_rows = db.execute(
        select(
            StudentQuizAttempt.topic_id,
            func.max(StudentQuizAttempt.score_percent),
            func.max(StudentQuizAttempt.stars_earned),
        )
        .where(StudentQuizAttempt.student_id == student_id)
        .group_by(StudentQuizAttempt.topic_id)
    ).all()
    best_by_topic = {
        int(tid): (int(score), int(stars)) for tid, score, stars in attempt_rows
    }

    subjects_map: dict[int, tuple[Subject, dict[int, tuple[Chapter, list[StudentTopicSummaryOut]]]]] = {}
    for topic, subj, chap in rows:
        if subj.id not in subjects_map:
            subjects_map[subj.id] = (subj, {})
        chapters_map = subjects_map[subj.id][1]
        if chap.id not in chapters_map:
            chapters_map[chap.id] = (chap, [])
        best_score, best_stars = best_by_topic.get(topic.id, (None, 0))
        chapters_map[chap.id][1].append(
            StudentTopicSummaryOut(
                id=topic.id,
                topic_order=topic.topic_order,
                title=topic.title,
                source_type=topic.source_type,
                color_theme=topic.color_theme,  # type: ignore[arg-type]
                quiz_count=len(topic.quiz_questions),
                best_score_percent=best_score,
                best_stars=best_stars,
            )
        )

    subject_cards: list[StudentSubjectCardOut] = []
    for idx, (subj_id, (subj, ch_map)) in enumerate(subjects_map.items()):
        chapters_out = [
            StudentChapterTopicsOut(
                id=chap.id,
                chapter_number=chap.chapter_number,
                title=chap.title,
                topics=topics_list,
            )
            for chap, topics_list in ch_map.values()
        ]
        total_topics = sum(len(c.topics) for c in chapters_out)
        subject_cards.append(
            StudentSubjectCardOut(
                id=subj_id,
                name=subj.name,
                description=subj.description,
                color_theme=COLOR_CYCLE[idx % len(COLOR_CYCLE)],
                chapters_count=len(chapters_out),
                topics_count=total_topics,
                chapters=chapters_out,
            )
        )

    total_stars = sum(stars for _, stars in best_by_topic.values())
    completed_quizzes = len(best_by_topic)

    return StudentLearningDashboardResponse(
        student_name=student_name,
        class_level=student_class,
        class_label=f"Class {student_class}",
        total_stars=total_stars,
        completed_quizzes=completed_quizzes,
        subjects=subject_cards,
    )


@router.get("/topics/{topic_id}", response_model=StudentLearningTopicDetailOut)
def get_student_learning_topic_detail(
    topic_id: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> StudentLearningTopicDetailOut:
    student_id, student_class, _ = _require_grades_1_to_9(student)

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
    if topic.class_level != student_class:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: this lesson belongs to Class {topic.class_level}.",
        )
    if not topic.is_published:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This learning topic is not published yet.",
        )

    best_row = db.execute(
        select(
            func.max(StudentQuizAttempt.score_percent),
            func.max(StudentQuizAttempt.stars_earned),
        ).where(
            StudentQuizAttempt.student_id == student_id,
            StudentQuizAttempt.topic_id == topic.id,
        )
    ).first()
    best_score = int(best_row[0]) if best_row and best_row[0] is not None else None
    best_stars = int(best_row[1]) if best_row and best_row[1] is not None else 0

    return StudentLearningTopicDetailOut(
        id=topic.id,
        class_level=topic.class_level,
        subject_id=topic.subject_id,
        subject_name=subject.name,
        chapter_id=topic.chapter_id,
        chapter_number=chapter.chapter_number,
        chapter_title=chapter.title,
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
        quiz_questions=[
            StudentQuizQuestionOut(
                id=q.id,
                question_order=q.question_order,
                question_text=q.question_text,
                options=list(q.options or []),
            )
            for q in sorted(topic.quiz_questions, key=lambda item: item.question_order)
        ],
        best_score_percent=best_score,
        best_stars=best_stars,
    )


@router.post("/topics/{topic_id}/quiz/submit", response_model=QuizSubmitResponse)
def submit_topic_quiz(
    topic_id: int,
    payload: QuizSubmitRequest,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> QuizSubmitResponse:
    student_id, student_class, _ = _require_grades_1_to_9(student)

    topic = db.execute(
        select(LearningTopic)
        .options(selectinload(LearningTopic.quiz_questions))
        .where(LearningTopic.id == topic_id)
    ).scalar_one_or_none()
    if topic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Learning topic not found."
        )
    if topic.class_level != student_class:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: this quiz belongs to Class {topic.class_level}.",
        )
    if not topic.is_published:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This quiz is not published yet.",
        )

    questions = sorted(topic.quiz_questions, key=lambda q: q.question_order)
    if not questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No quiz questions are available for this topic.",
        )

    answers_map = {a.question_id: a.selected_option_index for a in payload.answers}
    results: list[QuizQuestionFeedbackOut] = []
    correct_count = 0

    for q in questions:
        selected = answers_map.get(q.id, -1)
        if selected == -1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Please answer question #{q.question_order} before submitting.",
            )
        is_correct = selected == q.correct_option_index
        if is_correct:
            correct_count += 1
        results.append(
            QuizQuestionFeedbackOut(
                question_id=q.id,
                question_text=q.question_text,
                selected_option_index=selected,
                correct_option_index=q.correct_option_index,
                is_correct=is_correct,
                explanation=q.explanation,
            )
        )

    total_q = len(questions)
    score_percent = round((correct_count / total_q) * 100)
    stars_earned = 3 if score_percent >= 80 else (2 if score_percent >= 50 else 1)
    encouragement = (
        "Roar-some! You earned 3 Dino Stars!"
        if stars_earned == 3
        else (
            "Great effort, Dino Explorer! 2 Dino Stars earned!"
            if stars_earned == 2
            else "Nice try! Review the lesson and try again for more Dino Stars!"
        )
    )

    attempt = StudentQuizAttempt(
        student_id=student_id,
        topic_id=topic.id,
        class_level=student_class,
        total_questions=total_q,
        correct_answers=correct_count,
        score_percent=score_percent,
        stars_earned=stars_earned,
    )
    db.add(attempt)
    db.commit()

    return QuizSubmitResponse(
        topic_id=topic.id,
        total_questions=total_q,
        correct_answers=correct_count,
        score_percent=score_percent,
        stars_earned=stars_earned,
        encouragement=encouragement,
        results=results,
    )
