from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import models, schemas, viewutils
from ..database import get_db
from ..deps import get_current_user, get_optional_user

router = APIRouter(prefix="/api", tags=["catalog"])

SKILLS = {"vocab", "grammar", "listening", "shadowing", "mixed"}


@router.get("/languages", response_model=list[schemas.LanguageOut])
def list_languages(db: Session = Depends(get_db)):
    langs = db.execute(
        select(models.Language).where(models.Language.is_active.is_(True)).order_by(models.Language.order_index)
    ).scalars().all()
    return [schemas.LanguageOut.model_validate(lang) for lang in langs]


@router.get("/courses", response_model=list[schemas.CourseSummary])
def list_courses(
    language: str | None = Query(default=None, description="Language code, e.g. ja"),
    level: str | None = Query(default=None, description="CEFR/JLPT/HSK/TOPIK level, e.g. A1 or N5"),
    skill: str | None = Query(default=None, description="Only courses containing lessons for this skill"),
    q: str | None = Query(default=None, max_length=80, description="Free-text search on title/subtitle/description"),
    db: Session = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
):
    stmt = select(models.Course).join(models.Language).where(models.Course.published.is_(True))
    if language:
        stmt = stmt.where(models.Language.code == language.lower())
    if level:
        stmt = stmt.where(models.Course.level == level.upper())
    if q:
        needle = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                models.Course.title.ilike(needle),
                models.Course.subtitle.ilike(needle),
                models.Course.description.ilike(needle),
                models.Language.name.ilike(needle),
            )
        )
    if skill and skill in SKILLS:
        stmt = stmt.where(
            models.Course.id.in_(select(models.Lesson.course_id).where(models.Lesson.skill == skill))
        )
    stmt = stmt.order_by(models.Language.order_index, models.Course.order_index)
    courses = db.execute(stmt).scalars().all()
    return [viewutils.course_to_summary(db, course, user) for course in courses]


@router.get("/courses/{course_id}", response_model=schemas.CourseDetailOut)
def get_course(
    course_id: int,
    db: Session = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
):
    course = db.get(models.Course, course_id)
    if not course or not course.published:
        raise HTTPException(status_code=404, detail="Course not found")
    return schemas.CourseDetailOut(
        course=viewutils.course_to_summary(db, course, user),
        lessons=[viewutils.lesson_to_summary(db, lesson, user) for lesson in course.lessons],
    )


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
    items = [viewutils.content_item_out(item) for item in lesson.items]
    return schemas.LessonDetail(**summary.model_dump(), course=course_summary, items=items)


# ---------- Enrollments ----------
@router.get("/enrollments", response_model=list[schemas.EnrollmentOut])
def my_enrollments(
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    rows = db.execute(
        select(models.Enrollment).where(models.Enrollment.user_id == user.id).order_by(models.Enrollment.id)
    ).scalars().all()
    return [
        schemas.EnrollmentOut(
            id=enrollment.id,
            language=schemas.LanguageOut.model_validate(enrollment.language),
            current_level=enrollment.current_level,
            target_level=enrollment.target_level,
            daily_goal_minutes=enrollment.daily_goal_minutes,
        )
        for enrollment in rows
    ]


@router.post("/enrollments", response_model=schemas.EnrollmentOut, status_code=status.HTTP_201_CREATED)
def enroll(
    payload: schemas.EnrollRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    language = db.get(models.Language, payload.language_id)
    if not language or not language.is_active:
        raise HTTPException(status_code=404, detail="Language not found")

    enrollment = db.execute(
        select(models.Enrollment).where(
            models.Enrollment.user_id == user.id, models.Enrollment.language_id == payload.language_id
        )
    ).scalar_one_or_none()
    if enrollment is None:
        enrollment = models.Enrollment(user_id=user.id, language_id=payload.language_id)
        db.add(enrollment)

    enrollment.current_level = payload.current_level.upper()
    enrollment.target_level = payload.target_level.upper()
    enrollment.daily_goal_minutes = payload.daily_goal_minutes
    db.commit()
    db.refresh(enrollment)
    return schemas.EnrollmentOut(
        id=enrollment.id,
        language=schemas.LanguageOut.model_validate(language),
        current_level=enrollment.current_level,
        target_level=enrollment.target_level,
        daily_goal_minutes=enrollment.daily_goal_minutes,
    )


@router.delete("/enrollments/{language_id}", status_code=status.HTTP_204_NO_CONTENT)
def unenroll(
    language_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    enrollment = db.execute(
        select(models.Enrollment).where(
            models.Enrollment.user_id == user.id, models.Enrollment.language_id == language_id
        )
    ).scalar_one_or_none()
    if not enrollment:
        raise HTTPException(status_code=404, detail="Not enrolled in that language")
    db.delete(enrollment)
    db.commit()
    return None
