"""Courses, Manual Batch Allocation, Teacher Assignment, Course Scheduling & Teacher Batch Roster APIs."""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.admin_scheduling import (
    _check_teacher_eligibility_and_overlap,
    parse_ist_schedule_window,
)
from app.core.config import Settings, get_settings
from app.core.security import require_admin, require_student, require_teacher
from app.db.session import get_db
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
from app.models.student import Student
from app.services.games_service import sync_student_rewards_and_progress
from app.models.teacher import (
    AcademyClassHistory,
    TeacherAccount,
    TeacherAuditLog,
    TeacherClassAssignment,
)
from app.schemas.courses import (
    AdminBatchCreateRequest,
    AdminBatchStudentTransferRequest,
    AdminBatchUpdateRequest,
    AdminCourseUpsertRequest,
    AdminScheduleCourseClassRequest,
    BatchStudentBriefOut,
    CourseBatchOut,
    CourseJoinResponse,
    CourseOut,
    CourseRegistrationRowOut,
    StudentMyCourseLessonOut,
    StudentMyCourseOut,
    TeacherStudentRosterItemOut,
)
from app.services.courses_service import (
    assign_student_to_batch_tx,
    ensure_default_courses_seeded,
    log_course_admin_audit,
    remove_student_from_batch_tx,
    student_batch_metrics,
)

IST_ZONE = ZoneInfo("Asia/Kolkata")

router = APIRouter(tags=["courses-batches"])


def _student_code(student_id: int) -> str:
    return f"STD{student_id:04d}"


def _serialize_course(
    db: Session,
    c: Course,
    reg: CourseRegistration | None = None,
    batch: CourseBatch | None = None,
    teacher: TeacherAccount | None = None,
) -> CourseOut:
    reg_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.course_id == c.id,
                CourseRegistration.status != "inactive",
            )
        ).scalar_one()
    )
    wait_cnt = int(
        db.execute(
            select(func.count(CourseRegistration.id)).where(
                CourseRegistration.course_id == c.id,
                CourseRegistration.status == "waiting_batch",
            )
        ).scalar_one()
    )
    batch_cnt = int(
        db.execute(
            select(func.count(CourseBatch.id)).where(CourseBatch.course_id == c.id)
        ).scalar_one()
    )
    return CourseOut(
        id=c.id,
        code=c.code,
        name=c.name,
        tamil_name=c.tamil_name or "",
        description=c.description or "",
        tamil_description=c.tamil_description or "",
        benefits=list(c.benefits_json or []),
        tamil_benefits=list(c.tamil_benefits_json or []),
        illustration_key=c.illustration_key or "vedic_maths",
        image_url=c.image_url,
        duration_label=c.duration_label or "8 Weeks",
        fee_amount=int(c.fee_amount or 0),
        currency=c.currency or "INR",
        is_active=bool(c.is_active),
        registration_id=reg.id if reg else None,
        registration_status=reg.status if reg else None,
        batch_id=batch.id if batch else (reg.batch_id if reg else None),
        batch_code=batch.batch_code if batch else None,
        batch_name=batch.batch_name if batch else None,
        teacher_name=teacher.full_name if teacher else None,
        registered_count=reg_cnt,
        waiting_count=wait_cnt,
        batch_count=batch_cnt,
    )


def _serialize_batch(db: Session, b: CourseBatch, include_students: bool = True) -> CourseBatchOut:
    course = db.get(Course, b.course_id)
    teacher = db.get(TeacherAccount, b.teacher_id) if b.teacher_id else None
    mems = list(
        db.execute(
            select(BatchStudentMembership)
            .where(
                BatchStudentMembership.batch_id == b.id,
                BatchStudentMembership.is_active.is_(True),
            )
            .order_by(BatchStudentMembership.joined_at.asc())
        ).scalars().all()
    )
    students_out: list[BatchStudentBriefOut] = []
    if include_students and mems:
        sids = [m.student_id for m in mems]
        stu_map = {
            s.id: s
            for s in db.execute(select(Student).where(Student.id.in_(sids))).scalars().all()
        }
        for m in mems:
            stu = stu_map.get(m.student_id)
            if stu is None:
                continue
            att_pct, _, _, qz_pct = student_batch_metrics(db, stu.id, b.course_id, b.id)
            summary, _, _ = sync_student_rewards_and_progress(db, stu.id, stu.class_level)
            students_out.append(
                BatchStudentBriefOut(
                    student_id=stu.id,
                    student_code=_student_code(stu.id),
                    student_name=stu.full_name,
                    class_level=stu.class_level,
                    email=stu.email,
                    phone_number=stu.phone_number,
                    joined_at=m.joined_at,
                    attendance_percent=att_pct,
                    quiz_score_avg=qz_pct,
                    learning_xp=int(summary.total_xp or 0),
                )
            )
    return CourseBatchOut(
        id=b.id,
        course_id=b.course_id,
        course_name=course.name if course else "Course",
        batch_code=b.batch_code,
        batch_name=b.batch_name,
        teacher_id=b.teacher_id,
        teacher_code=f"TEA{teacher.id:03d}" if teacher else None,
        teacher_name=teacher.full_name if teacher else "Unassigned",
        capacity=b.capacity,
        assigned_count=len(mems),
        start_date=b.start_date or "",
        end_date=b.end_date or "",
        class_days=b.class_days or "",
        class_timing=b.class_timing or "",
        status=b.status,
        students=students_out,
    )


# ── STUDENT PORTAL: EXPLORE COURSES, DIRECT JOIN & MY COURSES ────────────────


@router.get("/student/courses", response_model=list[CourseOut])
def student_list_courses(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> list[CourseOut]:
    ensure_default_courses_seeded(db)
    sid = int(student["student_id"])
    courses = list(
        db.execute(
            select(Course).where(Course.is_active.is_(True)).order_by(Course.sort_order.asc(), Course.id.asc())
        ).scalars().all()
    )
    regs = {
        r.course_id: r
        for r in db.execute(
            select(CourseRegistration).where(CourseRegistration.student_id == sid)
        ).scalars().all()
    }
    batch_ids = [r.batch_id for r in regs.values() if r.batch_id]
    batches = (
        {
            b.id: b
            for b in db.execute(select(CourseBatch).where(CourseBatch.id.in_(batch_ids))).scalars().all()
        }
        if batch_ids
        else {}
    )
    tids = [b.teacher_id for b in batches.values() if b.teacher_id]
    teachers = (
        {
            t.id: t
            for t in db.execute(select(TeacherAccount).where(TeacherAccount.id.in_(tids))).scalars().all()
        }
        if tids
        else {}
    )
    out: list[CourseOut] = []
    for c in courses:
        reg = regs.get(c.id)
        b = batches.get(reg.batch_id) if reg and reg.batch_id else None
        t = teachers.get(b.teacher_id) if b and b.teacher_id else None
        out.append(_serialize_course(db, c, reg=reg, batch=b, teacher=t))
    return out


@router.post("/student/courses/{course_id}/join", response_model=CourseJoinResponse)
def student_join_course(
    course_id: int,
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
    settings: Settings = Depends(get_settings),
) -> CourseJoinResponse:
    ensure_default_courses_seeded(db)
    sid = int(student["student_id"])
    course = db.get(Course, course_id)
    if course is None or not course.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found or inactive.")

    existing = db.execute(
        select(CourseRegistration).where(
            CourseRegistration.student_id == sid,
            CourseRegistration.course_id == course_id,
        )
    ).scalar_one_or_none()

    if existing is not None and existing.status in ("waiting_batch", "enrolled"):
        return CourseJoinResponse(
            registration_id=existing.id,
            course_id=course.id,
            course_name=course.name,
            status=existing.status,
            already_registered=True,
            message=(
                "You are already enrolled in a batch for this course."
                if existing.status == "enrolled"
                else "Course registration successful! Please wait for your batch and teacher allocation."
            ),
        )

    if int(course.fee_amount or 0) > 0:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Course fee is ₹{int(course.fee_amount or 0)}. "
                "Please complete Online UPI, Offline Payment, or Coupon submission for Admin verification."
            ),
        )

    if existing is not None:
        existing.status = "waiting_batch"
        existing.authorized_by_admin = False
        existing.batch_id = None
        existing.payment_required = False
        existing.payment_verified = False
        existing.enrollment_mode = "manual_unpaid"
        existing.payment_status = "deferred"
        existing.fee_amount_snapshot = int(course.fee_amount or 0)
        db.commit()
        db.refresh(existing)
        return CourseJoinResponse(
            registration_id=existing.id,
            course_id=course.id,
            course_name=course.name,
            status=existing.status,
            already_registered=False,
            message="Course registration successful! Please wait for your batch and teacher allocation.",
        )

    reg = CourseRegistration(
        student_id=sid,
        course_id=course.id,
        status="waiting_batch",
        batch_id=None,
        authorized_by_admin=False,
        payment_required=False,
        payment_verified=False,
        enrollment_mode="manual_unpaid",
        payment_status="deferred",
        refund_status="none",
        fee_amount_snapshot=int(course.fee_amount or 0),
    )
    db.add(reg)
    db.commit()
    db.refresh(reg)
    return CourseJoinResponse(
        registration_id=reg.id,
        course_id=course.id,
        course_name=course.name,
        status=reg.status,
        already_registered=False,
        message="Course registration successful! Please wait for your batch and teacher allocation.",
    )


@router.get("/student/courses/my-courses", response_model=list[StudentMyCourseOut])
def student_my_courses(
    db: Session = Depends(get_db),
    student: dict[str, Any] = Depends(require_student),
) -> list[StudentMyCourseOut]:
    ensure_default_courses_seeded(db)
    sid = int(student["student_id"])
    regs = list(
        db.execute(
            select(CourseRegistration)
            .where(
                CourseRegistration.student_id == sid,
                CourseRegistration.status.notin_(["inactive", "pending_payment"]),
            )
            .order_by(CourseRegistration.registered_at.desc())
        ).scalars().all()
    )
    if not regs:
        return []

    course_ids = [r.course_id for r in regs]
    courses = {c.id: c for c in db.execute(select(Course).where(Course.id.in_(course_ids))).scalars().all()}

    out: list[StudentMyCourseOut] = []
    for reg in regs:
        course = courses.get(reg.course_id)
        if course is None:
            continue
        batch = db.get(CourseBatch, reg.batch_id) if reg.batch_id else None
        teacher = db.get(TeacherAccount, batch.teacher_id) if batch and batch.teacher_id else None

        active_member = False
        if batch is not None and reg.authorized_by_admin and reg.status == "enrolled":
            mem = db.execute(
                select(BatchStudentMembership).where(
                    BatchStudentMembership.batch_id == batch.id,
                    BatchStudentMembership.student_id == sid,
                    BatchStudentMembership.is_active.is_(True),
                )
            ).scalar_one_or_none()
            active_member = mem is not None and batch.status == "active"

        lessons_out: list[StudentMyCourseLessonOut] = []
        att_pct = 0
        qz_pct = 0
        prog_pct = 0

        if batch is not None and active_member:
            att_pct, attended_cnt, total_cnt, qz_pct = student_batch_metrics(db, sid, course.id, batch.id)
            if total_cnt > 0:
                prog_pct = min(100, round((attended_cnt / total_cnt) * 100))

            cls_rows = list(
                db.execute(
                    select(AcademyClass)
                    .where(
                        AcademyClass.class_type == "live",
                        AcademyClass.is_published.is_(True),
                        AcademyClass.course_id == course.id,
                        AcademyClass.batch_id == batch.id,
                        AcademyClass.status != "draft",
                    )
                    .order_by(AcademyClass.scheduled_at.asc().nullslast(), AcademyClass.id.asc())
                ).scalars().all()
            )
            cls_ids = [c.id for c in cls_rows]
            att_by_cid: dict[int, AcademyLiveAttendance] = {}
            for a in db.execute(
                select(AcademyLiveAttendance)
                .where(
                    AcademyLiveAttendance.student_id == sid,
                    AcademyLiveAttendance.class_id.in_(cls_ids or [-1]),
                )
                .order_by(AcademyLiveAttendance.id.asc())
            ).scalars().all():
                if a.class_id not in att_by_cid:
                    att_by_cid[a.class_id] = a

            latest_sess_by_cid: dict[int, AcademyLiveSession] = {}
            if cls_ids:
                for s_row in db.execute(
                    select(AcademyLiveSession)
                    .where(AcademyLiveSession.class_id.in_(cls_ids))
                    .order_by(AcademyLiveSession.id.desc())
                ).scalars().all():
                    if s_row.class_id not in latest_sess_by_cid:
                        latest_sess_by_cid[s_row.class_id] = s_row

            # Compute genuine per-lesson live quiz percentage where conducted
            quiz_pct_by_cid: dict[int, int] = {}
            if latest_sess_by_cid:
                sess_to_cid = {s_obj.id: cid for cid, s_obj in latest_sess_by_cid.items()}
                lqs = list(
                    db.execute(
                        select(AcademyLiveQuiz).where(AcademyLiveQuiz.live_session_id.in_(list(sess_to_cid.keys())))
                    ).scalars().all()
                )
                if lqs:
                    lq_to_cid = {lq.id: sess_to_cid[lq.live_session_id] for lq in lqs if lq.live_session_id in sess_to_cid}
                    q_resps = list(
                        db.execute(
                            select(AcademyLiveQuizResponse).where(
                                AcademyLiveQuizResponse.live_quiz_id.in_(list(lq_to_cid.keys())),
                                AcademyLiveQuizResponse.student_id == sid,
                            )
                        ).scalars().all()
                    )
                    counts_by_cid: dict[int, list[int]] = {}
                    for r in q_resps:
                        cid_hit = lq_to_cid.get(r.live_quiz_id)
                        if cid_hit is None:
                            continue
                        bucket = counts_by_cid.setdefault(cid_hit, [0, 0])
                        bucket[1] += 1
                        if r.is_correct:
                            bucket[0] += 1
                    for cid_hit, (corr_n, tot_n) in counts_by_cid.items():
                        if tot_n > 0:
                            quiz_pct_by_cid[cid_hit] = round((corr_n / tot_n) * 100)

            now_utc = datetime.now(timezone.utc)
            for c in cls_rows:
                date_ist, start_ist, end_ist = "", "", ""
                sched_start_utc: datetime | None = None
                sched_end_utc: datetime | None = None
                if c.scheduled_at:
                    sched_start_utc = (
                        c.scheduled_at.replace(tzinfo=timezone.utc)
                        if c.scheduled_at.tzinfo is None
                        else c.scheduled_at.astimezone(timezone.utc)
                    )
                    s_ist = sched_start_utc.astimezone(IST_ZONE)
                    sched_end_utc = (
                        (
                            c.end_at.replace(tzinfo=timezone.utc)
                            if c.end_at.tzinfo is None
                            else c.end_at.astimezone(timezone.utc)
                        )
                        if c.end_at
                        else (sched_start_utc + timedelta(minutes=max(10, c.duration_minutes or 45)))
                    )
                    e_ist = sched_end_utc.astimezone(IST_ZONE)
                    date_ist = s_ist.strftime("%d %b %Y")
                    start_ist = s_ist.strftime("%I:%M %p")
                    end_ist = e_ist.strftime("%I:%M %p")

                latest_sess = latest_sess_by_cid.get(c.id)
                raw_status = (c.status or "scheduled").lower()
                live_now = bool(raw_status == "live" and latest_sess is not None and latest_sess.status == "live")
                started_early = False

                if live_now and latest_sess is not None:
                    resolved_status = "live"
                    bucket = "live"
                    if sched_start_utc and latest_sess.actual_started_at:
                        act_s = (
                            latest_sess.actual_started_at.replace(tzinfo=timezone.utc)
                            if latest_sess.actual_started_at.tzinfo is None
                            else latest_sess.actual_started_at.astimezone(timezone.utc)
                        )
                        started_early = act_s < sched_start_utc
                elif raw_status == "cancelled":
                    resolved_status = "cancelled"
                    bucket = "completed"
                elif raw_status in ("completed", "ended") or (
                    latest_sess is not None and latest_sess.status == "ended" and raw_status != "rescheduled"
                ):
                    resolved_status = "completed"
                    bucket = "completed"
                elif raw_status == "rescheduled":
                    resolved_status = "rescheduled"
                    bucket = "upcoming"
                elif sched_end_utc and now_utc > sched_end_utc:
                    resolved_status = "overdue"
                    bucket = "upcoming"
                elif sched_start_utc and now_utc >= sched_start_utc:
                    resolved_status = "not_started"
                    bucket = "upcoming"
                else:
                    resolved_status = "scheduled"
                    bucket = "upcoming"

                att = att_by_cid.get(c.id)
                lessons_out.append(
                    StudentMyCourseLessonOut(
                        class_id=c.id,
                        title=c.title,
                        topic=c.topic or c.title,
                        scheduled_date_ist=date_ist,
                        start_time_ist=start_ist,
                        end_time_ist=end_ist,
                        status=resolved_status,
                        lesson_bucket=bucket,
                        live_started=live_now,
                        can_join=live_now,
                        started_early=started_early,
                        actual_started_at=latest_sess.actual_started_at if latest_sess else None,
                        actual_ended_at=latest_sess.actual_ended_at if latest_sess else None,
                        attendance_status=att.attendance_status if att else "absent",
                        attendance_percent=int(att.attendance_percent if att else 0),
                        quiz_score_percent=int(quiz_pct_by_cid.get(c.id, 0)),
                    )
                )

        out.append(
            StudentMyCourseOut(
                registration_id=reg.id,
                course_id=course.id,
                course_code=course.code,
                course_name=course.name,
                tamil_course_name=course.tamil_name or course.name,
                illustration_key=course.illustration_key or "vedic_maths",
                image_url=course.image_url,
                duration_label=course.duration_label or "",
                registration_status="enrolled" if active_member else "waiting_batch",
                payment_status=reg.payment_status or "deferred",
                batch_id=batch.id if active_member and batch else None,
                batch_code=batch.batch_code if active_member and batch else None,
                batch_name=batch.batch_name if active_member and batch else None,
                teacher_id=teacher.id if active_member and teacher else None,
                teacher_name=teacher.full_name if active_member and teacher else None,
                class_days=batch.class_days if active_member and batch else None,
                class_timing=batch.class_timing if active_member and batch else None,
                start_date=batch.start_date if active_member and batch else None,
                end_date=batch.end_date if active_member and batch else None,
                attendance_percent=att_pct,
                quiz_performance_percent=qz_pct,
                course_progress_percent=prog_pct,
                lessons=lessons_out,
            )
        )
    return out


# ── ADMIN PORTAL: COURSE CRUD, REGISTRATION LIST, MANUAL BATCHES, SCHEDULE ───


@router.get("/admin/courses", response_model=list[CourseOut])
def admin_list_courses(
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[CourseOut]:
    ensure_default_courses_seeded(db)
    rows = list(db.execute(select(Course).order_by(Course.sort_order.asc(), Course.id.asc())).scalars().all())
    return [_serialize_course(db, c) for c in rows]


@router.post("/admin/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def admin_create_course(
    payload: AdminCourseUpsertRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> CourseOut:
    ensure_default_courses_seeded(db)
    code = (payload.code or payload.name.lower().replace(" ", "_"))[:60].strip("_") or f"crs_{uuid4().hex[:6]}"
    dup = db.execute(select(Course).where(Course.code == code)).scalar_one_or_none()
    if dup is not None:
        code = f"{code}_{uuid4().hex[:4]}"
    c = Course(
        code=code,
        name=payload.name.strip(),
        tamil_name=payload.tamil_name.strip() or payload.name.strip(),
        description=payload.description.strip(),
        tamil_description=payload.tamil_description.strip() or payload.description.strip(),
        benefits_json=payload.benefits,
        tamil_benefits_json=payload.tamil_benefits or payload.benefits,
        illustration_key=payload.illustration_key.strip() or "vedic_maths",
        image_url=payload.image_url,
        duration_label=payload.duration_label.strip() or "8 Weeks",
        fee_amount=payload.fee_amount,
        currency=payload.currency.strip() or "INR",
        is_active=payload.is_active,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return _serialize_course(db, c)


@router.patch("/admin/courses/{course_id}", response_model=CourseOut)
def admin_update_course(
    course_id: int,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> CourseOut:
    c = db.get(Course, course_id)
    if c is None:
        raise HTTPException(status_code=404, detail="Course not found.")
    for field in ("name", "tamil_name", "description", "tamil_description", "illustration_key", "image_url", "duration_label", "currency"):
        if field in payload and payload[field] is not None:
            setattr(c, field, str(payload[field]).strip() if payload[field] != "" else "")
    if "fee_amount" in payload and payload["fee_amount"] is not None:
        c.fee_amount = max(0, int(payload["fee_amount"]))
    if "is_active" in payload and payload["is_active"] is not None:
        c.is_active = bool(payload["is_active"])
    if "benefits" in payload and isinstance(payload["benefits"], list):
        c.benefits_json = [str(x).strip() for x in payload["benefits"] if str(x).strip()]
    if "tamil_benefits" in payload and isinstance(payload["tamil_benefits"], list):
        c.tamil_benefits_json = [str(x).strip() for x in payload["tamil_benefits"] if str(x).strip()]
    db.commit()
    db.refresh(c)
    return _serialize_course(db, c)


@router.get("/admin/courses/registrations", response_model=list[CourseRegistrationRowOut])
def admin_list_course_registrations(
    course_id: int | None = Query(default=None, ge=1),
    reg_status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[CourseRegistrationRowOut]:
    ensure_default_courses_seeded(db)
    stmt = (
        select(CourseRegistration, Student, Course)
        .join(Student, Student.id == CourseRegistration.student_id)
        .join(Course, Course.id == CourseRegistration.course_id)
    )
    if course_id is not None:
        stmt = stmt.where(CourseRegistration.course_id == course_id)
    if reg_status and reg_status != "all":
        stmt = stmt.where(CourseRegistration.status == reg_status)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Student.full_name.ilike(pat),
                Student.email.ilike(pat),
                Student.phone_number.ilike(pat),
                Course.name.ilike(pat),
            )
        )
    rows = db.execute(stmt.order_by(CourseRegistration.registered_at.desc())).all()

    bids = [r.batch_id for r, _, _ in rows if r.batch_id]
    batch_map = (
        {b.id: b for b in db.execute(select(CourseBatch).where(CourseBatch.id.in_(bids))).scalars().all()}
        if bids
        else {}
    )
    return [
        CourseRegistrationRowOut(
            registration_id=r.id,
            student_id=s.id,
            student_code=_student_code(s.id),
            student_name=s.full_name,
            class_level=s.class_level,
            email=s.email,
            phone_number=s.phone_number,
            course_id=c.id,
            course_name=c.name,
            registered_at=r.registered_at,
            status=r.status,
            batch_id=r.batch_id,
            batch_code=batch_map[r.batch_id].batch_code if r.batch_id and r.batch_id in batch_map else None,
            batch_name=batch_map[r.batch_id].batch_name if r.batch_id and r.batch_id in batch_map else None,
            authorized_by_admin=bool(r.authorized_by_admin),
            enrollment_mode=r.enrollment_mode or "manual_unpaid",
            payment_required=bool(r.payment_required),
            payment_verified=bool(r.payment_verified),
            payment_status=r.payment_status or "deferred",
            refund_status=r.refund_status or "none",
            transaction_reference=r.payment_reference or r.latest_payment_id or r.latest_order_id,
            fee_amount_snapshot=int(r.fee_amount_snapshot or 0),
        )
        for r, s, c in rows
    ]


@router.get("/admin/courses/batches", response_model=list[CourseBatchOut])
def admin_list_batches(
    course_id: int | None = Query(default=None, ge=1),
    teacher_id: int | None = Query(default=None, ge=1),
    batch_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[CourseBatchOut]:
    ensure_default_courses_seeded(db)
    stmt = select(CourseBatch)
    if course_id is not None:
        stmt = stmt.where(CourseBatch.course_id == course_id)
    if teacher_id is not None:
        stmt = stmt.where(CourseBatch.teacher_id == teacher_id)
    if batch_status and batch_status != "all":
        stmt = stmt.where(CourseBatch.status == batch_status)
    rows = list(db.execute(stmt.order_by(CourseBatch.created_at.desc(), CourseBatch.id.desc())).scalars().all())
    return [_serialize_batch(db, b, include_students=True) for b in rows]


@router.post("/admin/courses/batches", response_model=CourseBatchOut, status_code=status.HTTP_201_CREATED)
def admin_create_batch(
    payload: AdminBatchCreateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> CourseBatchOut:
    course = db.get(Course, payload.course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found.")
    teacher = db.get(TeacherAccount, payload.teacher_id)
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=400, detail="Please assign an active teacher.")

    code_clean = payload.batch_code.strip().upper()
    dup = db.execute(select(CourseBatch).where(CourseBatch.batch_code == code_clean)).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(status_code=409, detail=f"Batch ID '{code_clean}' already exists. Please use a unique Batch ID.")

    unique_sids = list(dict.fromkeys(int(s) for s in payload.student_ids if int(s) > 0))
    if len(unique_sids) > payload.capacity:
        raise HTTPException(
            status_code=400,
            detail=f"Selected {len(unique_sids)} students exceed Batch Capacity ({payload.capacity}).",
        )

    batch = CourseBatch(
        course_id=course.id,
        batch_code=code_clean,
        batch_name=payload.batch_name.strip(),
        teacher_id=teacher.id,
        capacity=payload.capacity,
        start_date=payload.start_date.strip(),
        end_date=payload.end_date.strip(),
        class_days=payload.class_days.strip() or "Mon, Wed, Fri",
        class_timing=payload.class_timing.strip() or "04:00 PM - 05:00 PM",
        status=payload.status,
    )
    db.add(batch)
    db.flush()

    for sid in unique_sids:
        assign_student_to_batch_tx(
            db,
            batch=batch,
            student_id=sid,
            note="Manual batch creation",
            payment_enabled=bool(settings.PAYMENT_ENABLED),
        )

    log_course_admin_audit(
        db,
        teacher_id=teacher.id,
        admin_username=str(admin.get("sub", "admin")),
        action="batch_created",
        detail=f"Created batch {batch.batch_name} ({batch.batch_code}) for {course.name} with {len(unique_sids)} students.",
    )
    db.commit()
    db.refresh(batch)
    return _serialize_batch(db, batch, include_students=True)


@router.patch("/admin/courses/batches/{batch_id}", response_model=CourseBatchOut)
def admin_update_batch(
    batch_id: int,
    payload: AdminBatchUpdateRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> CourseBatchOut:
    batch = db.get(CourseBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found.")

    if payload.batch_code is not None:
        code_clean = payload.batch_code.strip().upper()
        dup = db.execute(
            select(CourseBatch).where(CourseBatch.batch_code == code_clean, CourseBatch.id != batch_id)
        ).scalar_one_or_none()
        if dup is not None:
            raise HTTPException(status_code=409, detail=f"Batch ID '{code_clean}' is already in use.")
        batch.batch_code = code_clean
    if payload.batch_name is not None:
        batch.batch_name = payload.batch_name.strip()
    if payload.capacity is not None:
        cur_cnt = int(
            db.execute(
                select(func.count(BatchStudentMembership.id)).where(
                    BatchStudentMembership.batch_id == batch_id,
                    BatchStudentMembership.is_active.is_(True),
                )
            ).scalar_one()
        )
        if payload.capacity < cur_cnt:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot reduce capacity below currently assigned students ({cur_cnt}).",
            )
        batch.capacity = payload.capacity
    if payload.start_date is not None:
        batch.start_date = payload.start_date.strip()
    if payload.end_date is not None:
        batch.end_date = payload.end_date.strip()
    if payload.class_days is not None:
        batch.class_days = payload.class_days.strip()
    if payload.class_timing is not None:
        batch.class_timing = payload.class_timing.strip()
    if payload.status is not None:
        batch.status = payload.status

    if payload.teacher_id is not None and payload.teacher_id != batch.teacher_id:
        new_teacher = db.get(TeacherAccount, payload.teacher_id)
        if new_teacher is None or not new_teacher.is_active:
            raise HTTPException(status_code=400, detail="Selected teacher must be active.")
        batch.teacher_id = new_teacher.id
        # Update upcoming scheduled/draft live classes of this batch to the reassigned teacher
        upcoming = list(
            db.execute(
                select(AcademyClass).where(
                    AcademyClass.batch_id == batch.id,
                    AcademyClass.class_type == "live",
                    AcademyClass.status.in_(["draft", "scheduled"]),
                )
            ).scalars().all()
        )
        for cls in upcoming:
            cls.teacher_id = new_teacher.id
            cls.teacher_name = new_teacher.full_name
            assign = db.execute(
                select(TeacherClassAssignment).where(TeacherClassAssignment.academy_class_id == cls.id)
            ).scalar_one_or_none()
            if assign is not None:
                assign.teacher_id = new_teacher.id
            else:
                db.add(
                    TeacherClassAssignment(
                        teacher_id=new_teacher.id,
                        academy_class_id=cls.id,
                        role_label="primary",
                        assigned_by_admin=str(admin.get("sub", "admin")),
                    )
                )
        log_course_admin_audit(
            db,
            teacher_id=new_teacher.id,
            admin_username=str(admin.get("sub", "admin")),
            action="batch_teacher_reassigned",
            detail=f"Assigned {new_teacher.full_name} to batch {batch.batch_name} ({batch.batch_code}).",
        )

    db.commit()
    db.refresh(batch)
    return _serialize_batch(db, batch, include_students=True)


@router.post("/admin/courses/batches/{batch_id}/students", response_model=CourseBatchOut)
def admin_add_students_to_batch(
    batch_id: int,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> CourseBatchOut:
    batch = db.get(CourseBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found.")
    sids = [int(x) for x in (payload.get("student_ids") or []) if int(x) > 0]
    if not sids:
        raise HTTPException(status_code=400, detail="Select at least one registered student.")
    for sid in dict.fromkeys(sids):
        assign_student_to_batch_tx(
            db,
            batch=batch,
            student_id=sid,
            note="Added manually by Admin",
            payment_enabled=bool(settings.PAYMENT_ENABLED),
        )
    db.commit()
    db.refresh(batch)
    return _serialize_batch(db, batch, include_students=True)


@router.delete("/admin/courses/batches/{batch_id}/students/{student_id}", response_model=CourseBatchOut)
def admin_remove_student_from_batch(
    batch_id: int,
    student_id: int,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> CourseBatchOut:
    batch = db.get(CourseBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found.")
    remove_student_from_batch_tx(db, batch=batch, student_id=student_id)
    db.commit()
    db.refresh(batch)
    return _serialize_batch(db, batch, include_students=True)


@router.post("/admin/courses/batches/transfer", response_model=CourseBatchOut)
def admin_transfer_student_batch(
    payload: AdminBatchStudentTransferRequest,
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
    settings: Settings = Depends(get_settings),
) -> CourseBatchOut:
    target = db.get(CourseBatch, payload.target_batch_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Target batch not found.")
    assign_student_to_batch_tx(
        db,
        batch=target,
        student_id=payload.student_id,
        note=payload.note.strip() or f"Transferred to {target.batch_name}",
        payment_enabled=bool(settings.PAYMENT_ENABLED),
    )
    db.commit()
    db.refresh(target)
    return _serialize_batch(db, target, include_students=True)


@router.get("/admin/courses/schedule")
def admin_list_course_schedules(
    course_id: int | None = Query(default=None, ge=1),
    batch_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    _: dict[str, Any] = Depends(require_admin),
) -> list[dict[str, Any]]:
    from app.api.v1.admin_scheduling import serialize_scheduled_class

    stmt = select(AcademyClass).where(
        AcademyClass.class_type == "live",
        AcademyClass.is_course_batch_class.is_(True),
    )
    if course_id is not None:
        stmt = stmt.where(AcademyClass.course_id == course_id)
    if batch_id is not None:
        stmt = stmt.where(AcademyClass.batch_id == batch_id)
    rows = list(db.execute(stmt.order_by(AcademyClass.scheduled_at.desc(), AcademyClass.id.desc())).scalars().all())

    out: list[dict[str, Any]] = []
    for cls in rows:
        t = db.get(TeacherAccount, cls.teacher_id) if cls.teacher_id else None
        c = db.get(Course, cls.course_id) if cls.course_id else None
        b = db.get(CourseBatch, cls.batch_id) if cls.batch_id else None
        stu_cnt = (
            int(
                db.execute(
                    select(func.count(BatchStudentMembership.id)).where(
                        BatchStudentMembership.batch_id == b.id,
                        BatchStudentMembership.is_active.is_(True),
                    )
                ).scalar_one()
            )
            if b
            else 0
        )
        base = serialize_scheduled_class(cls, teacher=t, student_count=stu_cnt).model_dump()
        base["course_id"] = cls.course_id
        base["course_name"] = c.name if c else cls.subject
        base["batch_id"] = cls.batch_id
        base["batch_code"] = b.batch_code if b else None
        base["batch_name"] = b.batch_name if b else None
        out.append(base)
    return out


@router.post("/admin/courses/schedule", status_code=status.HTTP_201_CREATED)
def admin_schedule_course_batch_class(
    payload: AdminScheduleCourseClassRequest,
    db: Session = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    from app.api.v1.admin_scheduling import serialize_scheduled_class

    course = db.get(Course, payload.course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found.")
    batch = db.get(CourseBatch, payload.batch_id)
    if batch is None or batch.course_id != course.id:
        raise HTTPException(status_code=400, detail="Selected batch does not belong to this course.")
    if batch.status != "active":
        raise HTTPException(status_code=400, detail="Only active batches can schedule new live classes.")

    tid = payload.teacher_id or batch.teacher_id
    if not tid:
        raise HTTPException(status_code=400, detail="Please assign a teacher to this batch first.")
    teacher = db.get(TeacherAccount, tid)
    if teacher is None or not teacher.is_active:
        raise HTTPException(status_code=400, detail="Assigned teacher must be active.")

    start_utc, end_utc, duration = parse_ist_schedule_window(
        payload.class_date, payload.start_time, payload.end_time
    )

    # 1. Check teacher time conflict across ALL existing live classes
    _check_teacher_eligibility_and_overlap(
        db,
        teacher=teacher,
        class_level=1,
        subject=course.name,
        board=batch.batch_name,
        start_utc=start_utc,
        end_utc=end_utc,
    )

    # 2. Check batch time conflict (prevent overlapping live classes for the same batch)
    batch_existing = list(
        db.execute(
            select(AcademyClass).where(
                AcademyClass.batch_id == batch.id,
                AcademyClass.class_type == "live",
            )
        ).scalars().all()
    )
    for row in batch_existing:
        if (row.status or "").lower() in {"cancelled", "completed", "ended", "archived"} or row.scheduled_at is None:
            continue
        r_start = (
            row.scheduled_at.replace(tzinfo=timezone.utc)
            if row.scheduled_at.tzinfo is None
            else row.scheduled_at.astimezone(timezone.utc)
        )
        r_end = (
            row.end_at.replace(tzinfo=timezone.utc)
            if row.end_at and row.end_at.tzinfo is None
            else (
                row.end_at.astimezone(timezone.utc)
                if row.end_at is not None
                else r_start + timedelta(minutes=max(1, row.duration_minutes or 30))
            )
        )
        if r_start < end_utc and r_end > start_utc:
            raise HTTPException(
                status_code=409,
                detail=f"Batch schedule conflict: '{batch.batch_name}' already has '{row.topic}' at that time.",
            )

    admin_user = str(admin.get("sub", "admin"))
    lifecycle = "scheduled" if payload.publish_now else "draft"
    cls = AcademyClass(
        code=f"cb_{course.code[:12]}_{batch.id}_{uuid4().hex[:6]}",
        class_type="live",
        class_level=1,
        board=f"{course.name} • {batch.batch_name}",
        subject=course.name,
        chapter=batch.batch_name,
        topic=payload.topic.strip(),
        title=(payload.title.strip() or f"{course.name} ({batch.batch_name}) — {payload.topic.strip()}")[:175],
        description=payload.description.strip(),
        teacher_name=teacher.full_name,
        teacher_id=teacher.id,
        course_id=course.id,
        batch_id=batch.id,
        is_course_batch_class=True,
        language="en",
        scheduled_at=start_utc,
        end_at=end_utc,
        duration_minutes=duration,
        max_participants=batch.capacity,
        timezone_name="Asia/Kolkata",
        required_xp=0,
        reward_xp=40,
        status=lifecycle,
        is_published=bool(payload.publish_now),
    )
    db.add(cls)
    db.flush()

    db.add(
        TeacherClassAssignment(
            teacher_id=teacher.id,
            academy_class_id=cls.id,
            role_label="primary",
            assigned_by_admin=admin_user,
        )
    )
    db.add(
        AcademyClassHistory(
            class_id=cls.id,
            teacher_id=teacher.id,
            admin_username=admin_user,
            action="published" if payload.publish_now else "created_draft",
            detail=f"Scheduled {course.name} — {batch.batch_name} ({cls.topic}) for {teacher.full_name} on {payload.class_date} {payload.start_time}-{payload.end_time} IST.",
        )
    )
    db.add(
        TeacherAuditLog(
            teacher_id=teacher.id,
            admin_username=admin_user,
            action="course_class_scheduled",
            detail=f"Scheduled {course.name} ({batch.batch_name}): {cls.topic}.",
        )
    )
    db.commit()
    db.refresh(cls)

    stu_cnt = int(
        db.execute(
            select(func.count(BatchStudentMembership.id)).where(
                BatchStudentMembership.batch_id == batch.id,
                BatchStudentMembership.is_active.is_(True),
            )
        ).scalar_one()
    )
    out = serialize_scheduled_class(cls, teacher=teacher, student_count=stu_cnt).model_dump()
    out["course_id"] = course.id
    out["course_name"] = course.name
    out["batch_id"] = batch.id
    out["batch_code"] = batch.batch_code
    out["batch_name"] = batch.batch_name
    return out


# ── TEACHER PORTAL: MY BATCHES & MY STUDENTS ────────────────────────────────


@router.get("/teacher/courses/batches", response_model=list[CourseBatchOut])
def teacher_list_my_batches(
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> list[CourseBatchOut]:
    tid = int(teacher_claims["teacher_id"])
    rows = list(
        db.execute(
            select(CourseBatch)
            .where(CourseBatch.teacher_id == tid)
            .order_by(CourseBatch.created_at.desc(), CourseBatch.id.desc())
        ).scalars().all()
    )
    return [_serialize_batch(db, b, include_students=True) for b in rows]


@router.get("/teacher/courses/batches/{batch_id}/students", response_model=CourseBatchOut)
def teacher_get_batch_roster(
    batch_id: int,
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> CourseBatchOut:
    tid = int(teacher_claims["teacher_id"])
    batch = db.get(CourseBatch, batch_id)
    if batch is None or batch.teacher_id != tid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can view rosters only for batches assigned to your account.",
        )
    return _serialize_batch(db, batch, include_students=True)


@router.get("/teacher/courses/students", response_model=list[TeacherStudentRosterItemOut])
def teacher_list_my_students(
    course_id: int | None = Query(default=None, ge=1),
    batch_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    teacher_claims: dict[str, Any] = Depends(require_teacher),
) -> list[TeacherStudentRosterItemOut]:
    tid = int(teacher_claims["teacher_id"])
    batch_stmt = select(CourseBatch).where(CourseBatch.teacher_id == tid)
    if course_id is not None:
        batch_stmt = batch_stmt.where(CourseBatch.course_id == course_id)
    if batch_id is not None:
        batch_stmt = batch_stmt.where(CourseBatch.id == batch_id)
    batches = list(db.execute(batch_stmt.order_by(CourseBatch.id.asc())).scalars().all())
    if not batches:
        return []

    batch_map = {b.id: b for b in batches}
    courses = {
        c.id: c
        for c in db.execute(select(Course).where(Course.id.in_([b.course_id for b in batches]))).scalars().all()
    }
    mems = list(
        db.execute(
            select(BatchStudentMembership)
            .where(
                BatchStudentMembership.batch_id.in_(list(batch_map.keys())),
                BatchStudentMembership.is_active.is_(True),
            )
            .order_by(BatchStudentMembership.joined_at.asc())
        ).scalars().all()
    )
    if not mems:
        return []

    sids = list({m.student_id for m in mems})
    stu_map = {s.id: s for s in db.execute(select(Student).where(Student.id.in_(sids))).scalars().all()}

    out: list[TeacherStudentRosterItemOut] = []
    for m in mems:
        stu = stu_map.get(m.student_id)
        b = batch_map.get(m.batch_id)
        c = courses.get(m.course_id)
        if stu is None or b is None or c is None:
            continue
        att_pct, attended_cnt, total_cnt, qz_pct = student_batch_metrics(db, stu.id, c.id, b.id)
        summary, _, _ = sync_student_rewards_and_progress(db, stu.id, stu.class_level)
        out.append(
            TeacherStudentRosterItemOut(
                student_id=stu.id,
                student_code=_student_code(stu.id),
                student_name=stu.full_name,
                class_level=stu.class_level,
                course_id=c.id,
                course_name=c.name,
                batch_id=b.id,
                batch_code=b.batch_code,
                batch_name=b.batch_name,
                attendance_percent=att_pct,
                attended_classes=attended_cnt,
                total_classes=total_cnt,
                quiz_performance_percent=qz_pct,
                learning_xp=int(summary.total_xp or 0),
                learning_level=int(summary.level or 1),
                status="active",
            )
        )
    return out
