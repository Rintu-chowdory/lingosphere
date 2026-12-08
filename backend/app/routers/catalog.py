from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas, viewutils
from ..database import get_db
from ..deps import get_current_user, get_optional_user

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/languages", response_model=list[schemas.LanguageOut])
def list_languages(db: Session = Depends(get_db)):
    langs = db.execute(
        select(models.Language).where(models.Language.is_active.is_(True)).order_by(models.Language.order_index)
    ).scalars().all()
    return [schemas.LanguageOut.model_validate(l) for l in langs]


@router.get("/courses", response_model=list[schemas.CourseSummary])
def list_courses(
    language: str | None = Query(default=None, description="Language code, e.g. ja"),
    level: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
):
    stmt = select(models.Course).join(models.Language).where(models.Course.published.is_(True))
    if language:
        stmt = stmt.where(models.Language.code == language)
    if level:
        stmt = stmt.where(models.Course.level == level)
    stmt = stmt.order_by(models.Language.order_index, models.Course.order_index)
    courses = db.execute(stmt).scalars().all()
    return [viewutils.course_to_summary(db, c, user) for c in courses]


@router.get("/courses/{course_id}", response_model=dict)
def get_course(
    course_id: int,
    db: Session = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
):
    course = db.get(models.Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    lessons = [viewutils.lesson_to_summary(db, l, user) for l in course.lessons]
    return {
        "course": viewutils.course_to_summary(db, course, user).model_dump(),
        "lessons": [l.model_dump() for l in lessons],
    }


@router.get("/lessons/{lesson_id}", response_model=schemas.LessonDetail)
def get_lesson(
    lesson_id: int,
    db: Session = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
):
    lesson = db.get(models.Lesson, lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    summary = viewutils.lesson_to_summary(db, lesson, user)
    course_summary = viewutils.course_to_summary(db, lesson.course, user)
    items = [schemas.ContentItemOut.model_validate(i) for i in lesson.items]
    return schemas.LessonDetail(**summary.model_dump(), course=course_summary, items=items)


# ---------- Enrollments ----------
@router.get("/enrollments", response_model=list[dict])
def my_enrollments(
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    rows = db.execute(select(models.Enrollment).where(models.Enrollment.user_id == user.id)).scalars().all()
    return [
        {
            "id": e.id,
            "language": schemas.LanguageOut.model_validate(e.language).model_dump(),
            "current_level": e.current_level,
            "target_level": e.target_level,
            "daily_goal_minutes": e.daily_goal_minutes,
        }
        for e in rows
    ]


@router.post("/enrollments", response_model=dict, status_code=201)
def enroll(
    language_id: int = Query(...),
    current_level: str = "A1",
    target_level: str = "B1",
    daily_goal_minutes: int = 15,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    lang = db.get(models.Language, language_id)
    if not lang:
        raise HTTPException(status_code=404, detail="Language not found")
    existing = db.execute(
        select(models.Enrollment).where(
            models.Enrollment.user_id == user.id, models.Enrollment.language_id == language_id
        )
    ).scalar_one_or_none()
    if existing:
        existing.current_level = current_level
        existing.target_level = target_level
        existing.daily_goal_minutes = daily_goal_minutes
        db.commit()
        db.refresh(existing)
        return {"id": existing.id, "language": lang.code, "current_level": existing.current_level}

    enr = models.Enrollment(
        user_id=user.id,
        language_id=language_id,
        current_level=current_level,
        target_level=target_level,
        daily_goal_minutes=daily_goal_minutes,
    )
    db.add(enr)
    db.commit()
    db.refresh(enr)
    return {"id": enr.id, "language": lang.code, "current_level": enr.current_level}
