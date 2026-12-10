"""Shared helpers to serialise ORM objects with per-user progress context."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, schemas

#: Kinds the server grades. Their answer key is withheld until the attempt is
#: submitted, so the correct option is never sent to the browser up front.
SERVER_GRADED_KINDS = {"grammar", "listening"}

#: Payload fields that would give away the answer before it is answered.
WITHHELD_PAYLOAD_KEYS = {
    "grammar": ("correct_index", "note"),
    "listening": ("correct_index", "transcript", "reading", "translation"),
}


def content_item_out(item: models.ContentItem) -> schemas.ContentItemOut:
    """Serialise an activity for the learner, hiding the answer key if needed."""
    payload = dict(item.payload or {})
    answer = item.answer or ""
    explanation = item.explanation or ""
    if item.kind in SERVER_GRADED_KINDS:
        for key in WITHHELD_PAYLOAD_KEYS.get(item.kind, ()):
            payload.pop(key, None)
        answer = ""
        explanation = ""
    return schemas.ContentItemOut(
        id=item.id,
        kind=item.kind,
        order_index=item.order_index,
        prompt=item.prompt,
        answer=answer,
        explanation=explanation,
        payload=payload,
        points=item.points,
    )


def course_to_summary(db: Session, course: models.Course, user: models.User | None) -> schemas.CourseSummary:
    lesson_ids = [lesson.id for lesson in course.lessons]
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
        skills=sorted({lesson.skill for lesson in course.lessons if lesson.skill}),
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
