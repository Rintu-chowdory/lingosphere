from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas, services, viewutils
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])

SKILL_LABELS = {
    "vocab": "vocabulary building",
    "grammar": "grammar",
    "listening": "listening comprehension",
    "shadowing": "pronunciation & speaking",
}


@router.get("", response_model=schemas.RecommendationOut)
def recommendations(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    enrollments = db.execute(select(models.Enrollment).where(models.Enrollment.user_id == user.id)).scalars().all()
    lang_ids = [e.language_id for e in enrollments]

    # Identify the weakest skill (only if there is enough signal).
    skill_rows = db.execute(
        select(
            models.Attempt.kind,
            func.count(),
            func.sum(func.cast(models.Attempt.correct, models.Integer)),
        )
        .where(models.Attempt.user_id == user.id)
        .group_by(models.Attempt.kind)
    ).all()
    focus_skill = None
    worst = 101
    for kind, attempts, correct in skill_rows:
        if attempts >= 3:
            acc = 100 * int(correct or 0) / attempts
            if acc < worst:
                worst = acc
                focus_skill = kind

    if lang_ids:
        courses = db.execute(
            select(models.Course)
            .where(models.Course.language_id.in_(lang_ids), models.Course.published.is_(True))
            .order_by(models.Course.language_id, models.Course.order_index)
        ).scalars().all()
    else:
        # Not enrolled yet: surface the flagship course list.
        courses = db.execute(
            select(models.Course).where(models.Course.published.is_(True)).order_by(models.Course.order_index)
        ).scalars().all()

    recommended: list[schemas.RecommendedLesson] = []
    for course in courses:
        lessons = course.lessons
        if not lessons:
            continue
        prog_rows = db.execute(
            select(models.LessonProgress).where(
                models.LessonProgress.user_id == user.id,
                models.LessonProgress.lesson_id.in_([lesson.id for lesson in lessons]),
            )
        ).scalars().all()
        prog_map = {p.lesson_id: p for p in prog_rows}
        completed_in_course = any(p.status == "completed" for p in prog_rows)
        if len(prog_map) >= len(lessons) and completed_in_course and all(
            prog_map.get(lesson.id) and prog_map[lesson.id].status == "completed" for lesson in lessons
        ):
            continue  # course fully done

        candidate = None
        reason = "Recommended for your level"
        priority = 50
        for lesson in lessons:
            p = prog_map.get(lesson.id)
            if p and p.status == "in_progress":
                candidate, reason, priority = lesson, "Continue where you left off", 100
                break
        if candidate is None:
            for lesson in lessons:
                p = prog_map.get(lesson.id)
                if not p or p.status != "completed":
                    candidate = lesson
                    reason = "Keep your momentum going" if completed_in_course else "Start a new course"
                    priority = 80 if completed_in_course else 60
                    break
        if candidate is None:
            continue

        if focus_skill and candidate.skill == focus_skill:
            priority += 15
            reason = f"Targets your weakest area: {SKILL_LABELS.get(focus_skill, focus_skill)}"

        recommended.append(
            schemas.RecommendedLesson(
                lesson=viewutils.lesson_to_summary(db, candidate, user),
                course=viewutils.course_to_summary(db, course, user),
                reason=reason,
                priority=priority,
            )
        )

    recommended.sort(key=lambda r: r.priority, reverse=True)
    recommended = recommended[:5]

    # Suggest a brand-new language the learner has not started.
    suggested = db.execute(
        select(models.Language)
        .where(models.Language.is_active.is_(True), models.Language.id.notin_(lang_ids or [-1]))
        .order_by(models.Language.order_index)
    ).scalars().first()

    review_due = services.review_stats(db, user.id)["due"]

    if review_due:
        noun = "activity" if review_due == 1 else "activities"
        headline = f"{review_due} {noun} due for review"
        message = "A few minutes of spaced repetition now locks in what you already learned."
    elif focus_skill:
        headline = f"Focus on {SKILL_LABELS.get(focus_skill, focus_skill)}"
        message = (
            f"Your recent accuracy in {SKILL_LABELS.get(focus_skill, focus_skill)} is your weakest, "
            "so these lessons are prioritised to close the gap."
        )
    elif recommended:
        headline = "Pick up where you left off"
        message = "A short daily session keeps your streak alive and your memory fresh."
    else:
        headline = "Start your first lesson"
        message = "Choose a language and begin your personalised journey."

    return schemas.RecommendationOut(
        focus_skill=focus_skill,
        headline=headline,
        message=message,
        recommended=recommended,
        suggested_language=schemas.LanguageOut.model_validate(suggested) if suggested else None,
        review_due=review_due,
    )
