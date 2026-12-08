"""Shared helpers to serialise ORM objects with per-user progress context."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, schemas


def course_to_summary(db: Session, course: models.Course, user: models.User | None) -> schemas.CourseSummary:
    lesson_ids = [l.id for l in course.lessons]
    lesson_count = len(lesson_ids)
    completed = 0
    if user and lesson_ids:
        completed = int(
            db.execute(
                select(func.count())
                .select_from(models.LessonProgress)
                .where(
                    models.LessonProgress.user_id == user.id,
                    models.LessonProgress.lesson_id.in_(lesson_ids),
                    models.LessonProgress.status == "completed",
                )
            ).scalar_one()
        )
    percent = round(100 * completed / lesson_count) if lesson_count else 0
    return schemas.CourseSummary(
        id=course.id,
        code=course.code,
        level=course.level,
        title=course.title,
        subtitle=course.subtitle,
        description=course.description,
        emoji=course.emoji,
        color=course.color,
        order_index=course.order_index,
        language=schemas.LanguageOut.model_validate(course.language),
        lesson_count=lesson_count,
        completed_lessons=completed,
        progress_percent=percent,
    )


def lesson_to_summary(db: Session, lesson: models.Lesson, user: models.User | None) -> schemas.LessonSummary:
    status = "not_started"
    score = 0
    if user:
        prog = db.execute(
            select(models.LessonProgress).where(
                models.LessonProgress.user_id == user.id, models.LessonProgress.lesson_id == lesson.id
            )
        ).scalar_one_or_none()
        if prog:
            status = prog.status
            score = prog.score
    return schemas.LessonSummary(
        id=lesson.id,
        course_id=lesson.course_id,
        title=lesson.title,
        title_native=lesson.title_native,
        description=lesson.description,
        skill=lesson.skill,
        order_index=lesson.order_index,
        xp_reward=lesson.xp_reward,
        estimated_minutes=lesson.estimated_minutes,
        item_count=len(lesson.items),
        status=status,
        score=score,
    )
