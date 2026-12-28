"""Business logic for Courses, Manual Batches, Teacher Assignments & Strict Live Class Authorization."""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.academy import (
    AcademyClass,
    AcademyLiveAttendance,
    AcademyLiveQuiz,
    AcademyLiveQuizResponse,
    AcademyLiveSession,
)
from app.models.courses import (
    BatchStudentMembership,
    Course,
    CourseBatch,
    CourseRegistration,
)
from app.models.rewards import StudentProgress
from app.models.student import Student
from app.models.teacher import TeacherAccount, TeacherAuditLog

DEFAULT_COURSES_CATALOG: list[dict[str, Any]] = [
    {
        "code": "vedic_maths",
        "name": "Vedic Maths",
        "tamil_name": "வேத கணிதம்",
        "description": "Fast mental arithmetic tricks, sutras, and speed calculation techniques for confident problem solving.",
        "tamil_description": "விரைவான மனக் கணக்கு மற்றும் எளிய வேத கணித சூத்திரங்களைக் கற்றுக்கொள்ளுங்கள்.",
        "benefits_json": [
            "3x faster mental multiplication & squares",
            "Eliminates math fear in exams",
            "Sharpens pattern recognition & logic",
        ],
        "tamil_benefits_json": [
            "வேகமான மனக் கணக்குப் பயிற்சி",
            "கணித பயத்தை நீக்கும் எளிய முறைகள்",
            "தர்க்க சிந்தனை வளர்ச்சி",
        ],
        "illustration_key": "vedic_maths",
        "duration_label": "8 Weeks • Interactive Live",
        "fee_amount": 1,
        "sort_order": 1,
    },
    {
        "code": "abacus",
        "name": "Abacus",
        "tamil_name": "அபாகஸ் கணிதம்",
        "description": "Visual bead calculation, Anzan mental visualization, and whole-brain concentration training for young learners.",
        "tamil_description": "மணிச்சட்டப் பயிற்சி மூலம் கூர்மையான நினைவாற்றல் மற்றும் வேகக் கணக்குத் திறன்.",
        "benefits_json": [
            "Boosts photographic memory & concentration",
            "Strong foundation in rapid mental calculation",
            "Guided practice with live teacher feedback",
        ],
        "tamil_benefits_json": [
            "நினைவாற்றல் மற்றும் கவனம் அதிகரிப்பு",
            "அபாகஸ் மணி மற்றும் மனக் காட்சி பயிற்சி",
            "நேரடி ஆசிரியர் வழிகாட்டுதல்",
        ],
        "illustration_key": "abacus",
        "duration_label": "10 Weeks • Interactive Live",
        "fee_amount": 1,
        "sort_order": 2,
    },
    {
        "code": "phonics",
        "name": "Phonics",
        "tamil_name": "ஆங்கில ஒலியியல் (Phonics)",
        "description": "Master letter sounds, blending, digraphs, and fluent reading pronunciation step by step.",
        "tamil_description": "ஆங்கில எழுத்து ஒலிகள், சொற்கள் இணைப்பு மற்றும் சரளமான வாசிப்புப் பயிற்சி.",
        "benefits_json": [
            "Clear English reading & spelling confidence",
            "Interactive voice repetition with teacher",
            "Sight words, blends & reading fluency",
        ],
        "tamil_benefits_json": [
            "தெளிவான ஆங்கில உச்சரிப்பு & எழுத்துக்கூட்டல்",
            "ஆசிரியருடன் நேரடி ஒலிப் பயிற்சி",
            "வேகமாக வாசிக்கும் திறன்",
        ],
        "illustration_key": "phonics",
        "duration_label": "8 Weeks • Interactive Live",
        "fee_amount": 1,
        "sort_order": 3,
    },
    {
        "code": "chess",
        "name": "Chess",
        "tamil_name": "சதுரங்கம் (Chess)",
        "description": "Strategic board thinking, openings, tactical forks/pins, and critical planning in fun guided sessions.",
        "tamil_description": "சதுரங்க நகர்வுகள், தந்திரங்கள் மற்றும் திட்டமிடும் திறனை வளர்க்கும் நேரடிப் பயிற்சி.",
        "benefits_json": [
            "Develops strategic planning & patience",
            "Step-by-step tactics & endgame skills",
            "Friendly puzzle challenges in every class",
        ],
        "tamil_benefits_json": [
            "திட்டமிடல் & கூர்மையான சிந்தனைத் திறன்",
            "சதுரங்க தந்திரங்கள் & போட்டிப் பயிற்சி",
            "வகுப்பு வாரியான புதிர் சவால்கள்",
        ],
        "illustration_key": "chess",
        "duration_label": "12 Weeks • Interactive Live",
        "fee_amount": 1,
        "sort_order": 4,
    },
]


def ensure_default_courses_seeded(db: Session) -> None:
    """Idempotently populate the initial 4 DinoSpeak courses without overwriting admin edits."""
    existing = set(db.execute(select(Course.code)).scalars().all())
    added = False
    for row in DEFAULT_COURSES_CATALOG:
        if row["code"] in existing:
            continue
        db.add(
            Course(
                code=row["code"],
                name=row["name"],
                tamil_name=row["tamil_name"],
                description=row["description"],
                tamil_description=row["tamil_description"],
                benefits_json=row["benefits_json"],
                tamil_benefits_json=row["tamil_benefits_json"],
                illustration_key=row["illustration_key"],
                duration_label=row["duration_label"],
                fee_amount=row["fee_amount"],
                currency="INR",
                is_active=True,
                sort_order=row["sort_order"],
            )
        )
        added = True
    if added:
        db.commit()


def verify_student_course_batch_live_access(
    db: Session,
    *,
    student_id: int,
    academy_class: AcademyClass,
) -> tuple[bool, str, CourseRegistration | None, CourseBatch | None]:
    """
    Strictly enforce all 8 backend checks before allowing a student into a course-batch live class:
    1. Valid authenticated student (passed via require_student)
    2. Student registered for the relevant course
    3. Admin authorized enrollment via manual batch allocation (authorized_by_admin=True & status='enrolled')
    4. Student belongs to the exact assigned batch
    5. Batch membership is active and batch is active
    6. Live session/class belongs to that course and batch
    7. Future payment readiness (only enforce payment_status if reg.payment_required=True)
    8. Teacher session active status is checked by the live caller/waiting room
    """
    if not academy_class.is_course_batch_class and academy_class.batch_id is None and academy_class.course_id is None:
        return True, "legacy_class", None, None

    if not academy_class.course_id or not academy_class.batch_id:
        return False, "This live class is missing course and batch assignment.", None, None

    batch = db.get(CourseBatch, academy_class.batch_id)
    if batch is None or batch.course_id != academy_class.course_id or batch.status != "active":
        return False, "The assigned batch for this live class is inactive or unavailable.", None, None

    reg = db.execute(
        select(CourseRegistration).where(
            CourseRegistration.student_id == student_id,
            CourseRegistration.course_id == academy_class.course_id,
        )
    ).scalar_one_or_none()
    if reg is None or reg.status == "inactive":
        return False, "You are not registered for this course.", None, batch

    if not reg.authorized_by_admin or reg.status != "enrolled" or reg.batch_id != academy_class.batch_id:
        return (
            False,
            "Access restricted: only students manually assigned to this exact batch by Admin can join.",
            reg,
            batch,
        )

    membership = db.execute(
        select(BatchStudentMembership).where(
            BatchStudentMembership.batch_id == academy_class.batch_id,
            BatchStudentMembership.course_id == academy_class.course_id,
            BatchStudentMembership.student_id == student_id,
            BatchStudentMembership.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if membership is None:
        return False, "Active batch membership not found for this live class.", reg, batch

    if reg.payment_required and (not reg.payment_verified or reg.payment_status not in ("paid", "waived")):
        return False, "Course fee payment confirmation is required before joining.", reg, batch

    return True, "ok", reg, batch


def assign_student_to_batch_tx(
    db: Session,
    *,
    batch: CourseBatch,
    student_id: int,
    note: str = "",
    payment_enabled: bool = False,
) -> CourseRegistration:
    """Manually allocate or transfer an eligible course-registered student into target batch."""
    reg = db.execute(
        select(CourseRegistration).where(
            CourseRegistration.student_id == student_id,
            CourseRegistration.course_id == batch.course_id,
        )
    ).scalar_one_or_none()
    if reg is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Student ID {student_id} is not registered for this course. Only registered students can be added.",
        )

    if reg.status == "pending_payment" or (
        reg.enrollment_mode in ("paid_online", "paid_offline", "zero_fee_coupon")
        and (not reg.payment_verified or reg.payment_status not in ("paid", "waived"))
    ):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Student cannot be allocated to a batch until course fee payment or zero-fee enrollment is verified by Admin.",
        )
    if reg.payment_required and (not reg.payment_verified or reg.payment_status not in ("paid", "waived")):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Admin payment verification is required before batch allocation.",
        )

    active_mem = db.execute(
        select(BatchStudentMembership).where(
            BatchStudentMembership.course_id == batch.course_id,
            BatchStudentMembership.student_id == student_id,
            BatchStudentMembership.is_active.is_(True),
        )
    ).scalar_one_or_none()

    if active_mem is not None and active_mem.batch_id == batch.id:
        reg.batch_id = batch.id
        reg.authorized_by_admin = True
        reg.status = "enrolled"
        return reg

    # Check target capacity before adding
    current_count = int(
        db.execute(
            select(func.count(BatchStudentMembership.id)).where(
                BatchStudentMembership.batch_id == batch.id,
                BatchStudentMembership.is_active.is_(True),
            )
        ).scalar_one()
    )
    if current_count >= batch.capacity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Batch '{batch.batch_name}' reached its capacity ({batch.capacity}). Increase capacity or pick another batch.",
        )

    now = datetime.now(timezone.utc)
    if active_mem is not None:
        # Preserve historical attendance & records while closing prior active batch membership cleanly
        active_mem.is_active = False
        active_mem.left_at = now
        if note:
            active_mem.transfer_note = note[:230]

    db.add(
        BatchStudentMembership(
            batch_id=batch.id,
            course_id=batch.course_id,
            student_id=student_id,
            registration_id=reg.id,
            is_active=True,
            joined_at=now,
            transfer_note=note[:230],
        )
    )
    reg.batch_id = batch.id
    reg.authorized_by_admin = True
    reg.status = "enrolled"
    return reg


def remove_student_from_batch_tx(
    db: Session,
    *,
    batch: CourseBatch,
    student_id: int,
    note: str = "Removed by Admin",
) -> None:
    now = datetime.now(timezone.utc)
    active_mem = db.execute(
        select(BatchStudentMembership).where(
            BatchStudentMembership.batch_id == batch.id,
            BatchStudentMembership.student_id == student_id,
            BatchStudentMembership.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if active_mem is not None:
        active_mem.is_active = False
        active_mem.left_at = now
        active_mem.transfer_note = note[:230]

    reg = db.execute(
        select(CourseRegistration).where(
            CourseRegistration.student_id == student_id,
            CourseRegistration.course_id == batch.course_id,
        )
    ).scalar_one_or_none()
    if reg is not None and reg.batch_id == batch.id:
        reg.batch_id = None
        reg.authorized_by_admin = False
        reg.status = "waiting_batch"


def student_batch_metrics(db: Session, student_id: int, course_id: int, batch_id: int | None) -> tuple[int, int, int, int]:
    """Return (attendance_percent, attended_classes, total_classes, quiz_performance_percent) for student in course/batch."""
    class_filter = [
        AcademyClass.class_type == "live",
        AcademyClass.course_id == course_id,
        AcademyClass.is_published.is_(True),
        AcademyClass.status != "cancelled",
    ]
    if batch_id is not None:
        class_filter.append(AcademyClass.batch_id == batch_id)
    cls_ids = list(db.execute(select(AcademyClass.id).where(*class_filter)).scalars().all())
    if not cls_ids:
        return 0, 0, 0, 0

    atts = list(
        db.execute(
            select(AcademyLiveAttendance).where(
                AcademyLiveAttendance.student_id == student_id,
                AcademyLiveAttendance.class_id.in_(cls_ids),
            )
        ).scalars().all()
    )
    attended = sum(1 for a in atts if a.attendance_status in ("present", "late"))
    ended_or_live_cnt = int(
        db.execute(
            select(func.count(AcademyClass.id)).where(
                AcademyClass.id.in_(cls_ids),
                AcademyClass.status.in_(["live", "ended", "completed"]),
            )
        ).scalar_one()
    )
    denom = max(1, ended_or_live_cnt)
    att_pct = round(sum(int(a.attendance_percent or 0) for a in atts) / denom) if atts else 0

    sess_ids = list(
        db.execute(
            select(AcademyLiveSession.id).where(AcademyLiveSession.class_id.in_(cls_ids))
        ).scalars().all()
    )
    quiz_pct = 0
    if sess_ids:
        quiz_ids = list(
            db.execute(
                select(AcademyLiveQuiz.id).where(AcademyLiveQuiz.live_session_id.in_(sess_ids))
            ).scalars().all()
        )
        if quiz_ids:
            q_resps = list(
                db.execute(
                    select(AcademyLiveQuizResponse).where(
                        AcademyLiveQuizResponse.live_quiz_id.in_(quiz_ids),
                        AcademyLiveQuizResponse.student_id == student_id,
                    )
                ).scalars().all()
            )
            if q_resps:
                correct = sum(1 for r in q_resps if r.is_correct)
                quiz_pct = round((correct / len(q_resps)) * 100)

    return min(100, att_pct), attended, len(cls_ids), min(100, quiz_pct)


def log_course_admin_audit(
    db: Session,
    *,
    teacher_id: int | None,
    admin_username: str,
    action: str,
    detail: str,
) -> None:
    if teacher_id is None:
        return
    db.add(
        TeacherAuditLog(
            teacher_id=teacher_id,
            admin_username=admin_username,
            action=action,
            detail=detail[:500],
        )
    )
