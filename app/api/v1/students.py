import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import create_student_access_token, hash_password
from app.db.session import get_db
from app.models.student import Student
from app.schemas.module_rounds import StudentForgotPasswordRequest
from app.schemas.student import (
    StudentCreate,
    StudentRegistrationResponse,
    normalize_email,
    phone_lookup_candidates,
)

logger = logging.getLogger("dinospeak.students")
router = APIRouter(prefix="/students", tags=["students"])


@router.post(
    "/register",
    response_model=StudentRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student (Class 1 to Class 12) and issue session token",
)
def register_student(
    payload: StudentCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StudentRegistrationResponse:
    """Validate and persist a new student while preventing duplicate email or phone accounts."""
    if payload.email:
        existing_email = db.execute(
            select(Student.id).where(Student.email == payload.email)
        ).scalar_one_or_none()
        if existing_email is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            )

    candidates = phone_lookup_candidates(payload.phone_number)
    existing_phone = db.execute(
        select(Student.id).where(Student.phone_number.in_(candidates or [payload.phone_number]))
    ).scalar_one_or_none()
    if existing_phone is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this mobile number is already registered.",
        )

    raw_secret = payload.password if payload.password is not None else payload.passcode
    student = Student(
        full_name=payload.full_name,
        email=payload.email,
        phone_number=payload.phone_number,
        class_level=payload.class_level,
        location=payload.location or "",
        pin_hash=hash_password(raw_secret or ""),
        account_status="active",
        last_login_at=None,
    )
    db.add(student)
    try:
        db.commit()
        db.refresh(student)
    except IntegrityError as exc:
        db.rollback()
        err_str = str(exc).lower()
        logger.info("Duplicate registration rejected by DB constraint")
        if "email" in err_str:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this mobile number is already registered.",
        ) from exc

    token, expires_in = create_student_access_token(
        student_id=student.id,
        class_level=student.class_level,
        full_name=student.full_name,
        settings=settings,
    )
    logger.info(
        "Registered student id=%s for Class %s", student.id, student.class_level
    )
    return StudentRegistrationResponse(
        id=student.id,
        full_name=student.full_name,
        email=student.email,
        phone_number=student.phone_number,
        class_level=student.class_level,
        class_label=f"Class {student.class_level}",
        location=student.location or "",
        account_status=student.account_status,
        created_at=student.created_at,
        last_login_at=student.last_login_at,
        message=f"Registration successful! Welcome to DinoSpeak, {student.full_name} (Class {student.class_level}).",
        access_token=token,
        expires_in=expires_in,
    )


@router.post(
    "/forgot-password",
    summary="Verify registered student email, mobile number, and class to reset password securely",
)
def reset_student_password(
    payload: StudentForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    clean_email = normalize_email(payload.email)
    candidates = phone_lookup_candidates(payload.phone_number)
    student = db.execute(
        select(Student).where(
            Student.email == clean_email,
            Student.phone_number.in_(candidates or [payload.phone_number]),
            Student.class_level == payload.class_level,
        )
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No student account matched that email address, mobile number, and class.",
        )

    student.pin_hash = hash_password(payload.new_password.strip())
    db.commit()
    logger.info("Student id=%s password reset cleanly", student.id)
    return {
        "message": "Your DinoSpeak password has been updated! You can now sign in with your new password."
    }
