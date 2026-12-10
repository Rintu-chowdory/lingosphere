from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas, services, viewutils
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/learning", tags=["learning"])


def _get_or_create_progress(db: Session, user_id: int, lesson_id: int) -> models.LessonProgress:
    progress = db.execute(
        select(models.LessonProgress).where(
            models.LessonProgress.user_id == user_id, models.LessonProgress.lesson_id == lesson_id
        )
    ).scalar_one_or_none()
    if progress is None:
        progress = models.LessonProgress(user_id=user_id, lesson_id=lesson_id, status="in_progress")
        db.add(progress)
        db.flush()
    return progress


def _reveal(item: models.ContentItem) -> dict:
    """Answer-side data that was withheld from the client until now."""
    payload = item.payload or {}
    reveal = {"answer": item.answer or "", "explanation": item.explanation or ""}
    for key in viewutils.WITHHELD_PAYLOAD_KEYS.get(item.kind, ()):
        if key in payload:
            reveal[key] = payload[key]
    return reveal


def _review_state(card: models.ReviewCard | None) -> schemas.ReviewState | None:
    if card is None:
        return None
    return schemas.ReviewState(
        due_on=card.due_on,
        interval_days=card.interval_days,
        reps=card.reps,
        ease=card.ease,
        mastered=card.mastered_at is not None,
    )


@router.post("/attempt", response_model=schemas.AttemptResult)
def submit_attempt(
    payload: schemas.AttemptRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Grade one activity, update the review schedule and award XP.

    Grading happens on the server: multiple-choice items are compared against the
    stored ``correct_index`` and text answers against the stored answer set, so a
    client can no longer claim ``correct: true`` for a quiz.
    """
    item = db.get(models.ContentItem, payload.item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")

    try:
        correct = services.grade(
            item,
            choice_index=payload.choice_index,
            text_answer=payload.text_answer,
            self_report=payload.correct,
        )
    except services.GradingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    card_before = services.get_card(db, user.id, item.id)
    xp_gained = services.attempt_xp(item, card_before, correct)

    if payload.choice_index is not None:
        raw_answer = str(payload.choice_index)
    elif payload.text_answer is not None:
        raw_answer = payload.text_answer
    else:
        raw_answer = "self-assessed"

    db.add(
        models.Attempt(
            user_id=user.id,
            item_id=item.id,
            lesson_id=item.lesson_id,
            kind=item.kind,
            correct=correct,
            score=xp_gained,
            user_answer=raw_answer[:1000],
            duration_ms=payload.duration_ms,
        )
    )

    card = services.schedule_review(db, user, item, correct)

    progress = _get_or_create_progress(db, user.id, item.lesson_id)
    progress.attempts = (progress.attempts or 0) + 1
    if progress.status != "completed":
        progress.status = "in_progress"

    services.touch_streak(user)
    services.grant_xp(db, user, xp_gained, source="attempt", ref_id=item.id)
    db.commit()
    db.refresh(user)

    new_achievements = services.evaluate_achievements(db, user)
    db.commit()
    db.refresh(user)

    return schemas.AttemptResult(
        correct=correct,
        score=xp_gained,
        xp_gained=xp_gained,
        total_xp=user.xp,
        streak=user.streak,
        answer=item.answer or "",
        explanation=item.explanation or "",
        reveal=_reveal(item),
        review=_review_state(card),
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
    if lesson is None:
        raise HTTPException(status_code=404, detail="Lesson not found")

    progress = _get_or_create_progress(db, user.id, lesson_id)
    first_completion = progress.status != "completed"
    progress.status = "completed"
    progress.score = max(progress.score or 0, payload.score)
    progress.completed_at = datetime.now(UTC).replace(tzinfo=None)

    xp_gained = services.lesson_completion_xp(lesson, payload.score, user.streak or 0, repeat=not first_completion)

    services.touch_streak(user)
    services.grant_xp(db, user, xp_gained, source="lesson", ref_id=lesson.id)
    db.commit()
    db.refresh(user)

    new_achievements = services.evaluate_achievements(db, user)
    db.commit()
    db.refresh(user)

    next_lesson = db.execute(
        select(models.Lesson)
        .where(models.Lesson.course_id == lesson.course_id, models.Lesson.order_index > lesson.order_index)
        .order_by(models.Lesson.order_index)
    ).scalars().first()

    return schemas.CompleteLessonResult(
        lesson_id=lesson.id,
        status=progress.status,
        score=progress.score,
        xp_gained=xp_gained,
        total_xp=user.xp,
        first_completion=first_completion,
        next_lesson_id=next_lesson.id if next_lesson else None,
        new_achievements=[schemas.AchievementOut.model_validate(a) for a in new_achievements],
    )


@router.get("/review", response_model=schemas.ReviewQueueOut)
def review_queue(
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Activities due for spaced-repetition review, oldest first."""
    cards = services.due_cards(db, user.id, limit=limit)
    due: list[schemas.ReviewItem] = []
    for card in cards:
        item = card.item
        lesson = item.lesson
        due.append(
            schemas.ReviewItem(
                item=viewutils.content_item_out(item),
                lesson=viewutils.lesson_to_summary(db, lesson, user),
                course=viewutils.course_to_summary(db, lesson.course, user),
                due_on=card.due_on,
                reps=card.reps,
                mastered=card.mastered_at is not None,
            )
        )
    return schemas.ReviewQueueOut(
        due=due,
        stats=schemas.ReviewStats(**services.review_stats(db, user.id)),
    )
