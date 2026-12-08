from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas, services
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/learning", tags=["learning"])


def _get_or_create_progress(db: Session, user_id: int, lesson_id: int) -> models.LessonProgress:
    prog = db.execute(
        select(models.LessonProgress).where(
            models.LessonProgress.user_id == user_id, models.LessonProgress.lesson_id == lesson_id
        )
    ).scalar_one_or_none()
    if not prog:
        prog = models.LessonProgress(user_id=user_id, lesson_id=lesson_id, status="in_progress")
        db.add(prog)
        db.flush()
    return prog


@router.post("/attempt", response_model=schemas.AttemptResult)
def submit_attempt(
    payload: schemas.AttemptRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    item = db.get(models.ContentItem, payload.item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    xp_gained = item.points if payload.correct else 0
    attempt = models.Attempt(
        user_id=user.id,
        item_id=item.id,
        lesson_id=item.lesson_id,
        kind=item.kind,
        correct=payload.correct,
        score=xp_gained,
        user_answer=(payload.user_answer or "")[:1000],
    )
    db.add(attempt)

    prog = _get_or_create_progress(db, user.id, item.lesson_id)
    prog.attempts = (prog.attempts or 0) + 1

    services.touch_streak(user)
    services.grant_xp(user, xp_gained)
    db.commit()
    db.refresh(user)

    new_achievements = services.evaluate_achievements(db, user)
    db.commit()
    db.refresh(user)

    return schemas.AttemptResult(
        correct=payload.correct,
        score=xp_gained,
        xp_gained=xp_gained,
        total_xp=user.xp,
        streak=user.streak,
        new_achievements=[schemas.AchievementOut.model_validate(a) for a in new_achievements],
    )


@router.post("/lessons/{lesson_id}/complete", response_model=schemas.CompleteLessonResult)
def complete_lesson(
    lesson_id: int,
    payload: schemas.CompleteLessonRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    lesson = db.get(models.Lesson, lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")

    prog = _get_or_create_progress(db, user.id, lesson_id)
    prog.status = "completed"
    prog.score = max(prog.score or 0, payload.score)
    prog.completed_at = datetime.utcnow()

    # XP: base lesson reward scaled by score, plus a small streak bonus.
    xp_gained = round(lesson.xp_reward * (payload.score / 100))
    streak_bonus = min(user.streak or 0, 10)
    xp_gained += streak_bonus

    services.touch_streak(user)
    services.grant_xp(user, xp_gained)
    db.commit()
    db.refresh(user)

    new_achievements = services.evaluate_achievements(db, user)
    db.commit()
    db.refresh(user)

    # Determine next lesson in the same course.
    next_lesson = db.execute(
        select(models.Lesson)
        .where(models.Lesson.course_id == lesson.course_id, models.Lesson.order_index > lesson.order_index)
        .order_by(models.Lesson.order_index)
    ).scalars().first()

    return schemas.CompleteLessonResult(
        lesson_id=lesson.id,
        status=prog.status,
        score=prog.score,
        xp_gained=xp_gained,
        total_xp=user.xp,
        new_achievements=[schemas.AchievementOut.model_validate(a) for a in new_achievements],
        next_lesson_id=next_lesson.id if next_lesson else None,
    )
