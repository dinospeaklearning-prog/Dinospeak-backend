"""Curated Class 1-12 subject catalog per education board (subjects only; never fake chapter names)."""

from __future__ import annotations

import logging
from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.study import Subject

logger = logging.getLogger(__name__)

EDUCATION_BOARDS: Final[tuple[str, ...]] = (
    "Tamil Nadu State Board",
    "CBSE",
    "ICSE",
)

NOTES_LANGUAGES: Final[tuple[str, ...]] = (
    "english",
    "tamil",
    "bilingual",
)


def _subjects_for_tier(class_level: int, board: str) -> list[str]:
    """Return authentic curriculum subject names for a class level (1-12) and education board."""
    normalized_board = board.strip()

    if class_level <= 2:
        base = ["English", "Mathematics", "Environmental Studies (EVS)"]
        if normalized_board == "Tamil Nadu State Board":
            return ["Tamil", "English", "Mathematics", "Environmental Studies (EVS)"]
        if normalized_board == "CBSE":
            return ["English", "Hindi", "Mathematics", "Environmental Studies (EVS)", "Tamil"]
        return ["English", "Mathematics", "Environmental Studies (EVS)", "Computer Basics"]

    if class_level <= 5:
        if normalized_board == "Tamil Nadu State Board":
            return ["Tamil", "English", "Mathematics", "Science", "Social Science"]
        if normalized_board == "CBSE":
            return ["English", "Hindi", "Mathematics", "Environmental Studies (EVS)", "Computer Science", "Tamil"]
        return ["English", "Mathematics", "Science", "Social Studies", "Computer Studies"]

    if class_level <= 10:
        if normalized_board == "Tamil Nadu State Board":
            return ["Tamil", "English", "Mathematics", "Science", "Social Science"]
        if normalized_board == "CBSE":
            return ["English", "Hindi", "Mathematics", "Science", "Social Science", "Information Technology", "Tamil"]
        return [
            "English",
            "Mathematics",
            "Physics",
            "Chemistry",
            "Biology",
            "History & Civics",
            "Geography",
            "Computer Applications",
        ]

    # Classes 11-12
    if normalized_board == "Tamil Nadu State Board":
        return [
            "Tamil",
            "English",
            "Mathematics",
            "Physics",
            "Chemistry",
            "Biology",
            "Botany",
            "Zoology",
            "Computer Science",
            "Computer Applications",
            "Commerce",
            "Accountancy",
            "Economics",
            "Business Mathematics & Statistics",
            "History",
        ]
    if normalized_board == "CBSE":
        return [
            "English Core",
            "Mathematics",
            "Applied Mathematics",
            "Physics",
            "Chemistry",
            "Biology",
            "Computer Science",
            "Informatics Practices",
            "Accountancy",
            "Business Studies",
            "Economics",
            "History",
            "Political Science",
            "Tamil",
        ]
    return [
        "English",
        "Mathematics",
        "Physics",
        "Chemistry",
        "Biology",
        "Computer Science",
        "Commerce",
        "Accounts",
        "Economics",
        "Business Studies",
    ]


def get_board_subject_catalog(class_level: int, education_board: str) -> list[str]:
    """Return canonical subject list for a given class (1-12) and education board."""
    if class_level < 1 or class_level > 12:
        raise ValueError("class_level must be between 1 and 12")
    board = education_board.strip() or "Tamil Nadu State Board"
    return _subjects_for_tier(class_level, board)


def ensure_board_subjects_seeded(
    db: Session,
    *,
    class_level: int,
    education_board: str,
) -> list[Subject]:
    """Idempotently ensure curated subjects exist in PostgreSQL for (class_level, education_board)."""
    board = education_board.strip() or "Tamil Nadu State Board"
    wanted_names = get_board_subject_catalog(class_level, board)

    existing = db.execute(
        select(Subject).where(
            Subject.class_level == class_level,
            Subject.education_board == board,
        )
    ).scalars().all()
    by_lower_name = {s.name.strip().lower(): s for s in existing}

    created = False
    for name in wanted_names:
        key = name.strip().lower()
        if key not in by_lower_name:
            subj = Subject(
                class_level=class_level,
                name=name,
                education_board=board,
                description=f"Class {class_level} {board} - {name}",
            )
            db.add(subj)
            created = True

    if created:
        db.commit()
        existing = db.execute(
            select(Subject).where(
                Subject.class_level == class_level,
                Subject.education_board == board,
            )
        ).scalars().all()

    return sorted(existing, key=lambda item: item.name.lower())
