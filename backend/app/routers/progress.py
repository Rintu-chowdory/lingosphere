from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from .. import models, schemas, services, viewutils
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/progress", tags=["progress"])


@router.get("/dashboard", response_model=schemas.DashboardOut)
def dashboard(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    info = services.level_info(user.xp or 0)

    completed_rows = db.execute(
        select(models.LessonProgress, models.Lesson)
        .join(models.Lesson, models.Lesson.id == models.LessonProgress.lesson_id)
        .where(models.LessonProgress.user_id == user.id, models.LessonProgress.status == "completed")
    ).all()
    lessons_completed = len(completed_rows)
    study_minutes = sum(lesson.estimated_minutes for _, lesson in completed_rows)

    courses_enrolled = int(
        db.execute(
            select(func.count()).select_from(models.Enrollment).where(models.Enrollment.user_id == user.id)
        ).scalar_one()
    )

    total_attempts = int(
        db.execute(select(func.count()).select_from(models.Attempt).where(models.Attempt.user_id == user.id)).scalar_one()
    )
    total_correct = int(
        db.execute(
            select(func.count())
            .select_from(models.Attempt)
            .where(models.Attempt.user_id == user.id, models.Attempt.correct.is_(True))
        ).scalar_one()
    )
    accuracy = round(100 * total_correct / total_attempts) if total_attempts else 0

    skill_rows = db.execute(
        select(
            models.Attempt.kind,
            func.count(),
            func.sum(cast(models.Attempt.correct, Integer)),
        )
        .where(models.Attempt.user_id == user.id)
        .group_by(models.Attempt.kind)
    ).all()
    skill_stats = []
    for kind, attempts, correct in skill_rows:
        correct = int(correct or 0)
        skill_stats.append(
            schemas.SkillStat(
                skill=kind,
                attempts=int(attempts),
                correct=correct,
                accuracy=round(100 * correct / attempts) if attempts else 0,
            )
        )
    skill_stats.sort(key=lambda s: s.attempts, reverse=True)

    recent = db.execute(
        select(models.Attempt, models.Lesson, models.ContentItem)
        .join(models.Lesson, models.Lesson.id == models.Attempt.lesson_id)
        .join(models.ContentItem, models.ContentItem.id == models.Attempt.item_id)
        .where(models.Attempt.user_id == user.id)
        .order_by(models.Attempt.created_at.desc(), models.Attempt.id.desc())
        .limit(8)
    ).all()
    recent_activity = [
        {
            "lesson": lesson.title,
            "kind": item.kind,
            "prompt": item.prompt,
            "correct": attempt.correct,
            "xp": attempt.score,
            "at": attempt.created_at.isoformat() if attempt.created_at else None,
        }
        for attempt, lesson, item in recent
    ]

    # XP ledger: exact daily totals, including lesson and achievement bonuses.
    today = services.utc_today()
    since = today - timedelta(days=6)
    weekly_rows = db.execute(
        select(func.date(models.XpEvent.created_at), func.sum(models.XpEvent.amount))
        .where(models.XpEvent.user_id == user.id, func.date(models.XpEvent.created_at) >= since.isoformat())
        .group_by(func.date(models.XpEvent.created_at))
    ).all()
    weekly_map = {day: int(xp or 0) for day, xp in weekly_rows}
    weekly_xp = [
        schemas.WeeklyXp(date=(since + timedelta(days=i)).isoformat(), xp=weekly_map.get((since + timedelta(days=i)).isoformat(), 0))
        for i in range(7)
    ]
    today_xp = weekly_map.get(today.isoformat(), 0)

    today_lessons = int(
        db.execute(
            select(func.count())
            .select_from(models.LessonProgress)
            .where(
                models.LessonProgress.user_id == user.id,
                models.LessonProgress.status == "completed",
                func.date(models.LessonProgress.completed_at) == today.isoformat(),
            )
        ).scalar_one()
    )

    goals = db.execute(
        select(models.Enrollment.daily_goal_minutes).where(models.Enrollment.user_id == user.id)
    ).scalars().all()
    daily_goal_minutes = max(goals) if goals else 15

    return schemas.DashboardOut(
        user=schemas.UserOut.model_validate(user),
        level=info["level"],
        level_title=info["title"],
        level_progress=info["progress_percent"],
        xp_to_next=info["xp_to_next"],
        total_xp=user.xp or 0,
        streak=user.streak or 0,
        best_streak=user.best_streak or 0,
        lessons_completed=lessons_completed,
        courses_enrolled=courses_enrolled,
        accuracy=accuracy,
        study_minutes=study_minutes,
        today_xp=today_xp,
        today_lessons=today_lessons,
        daily_goal_minutes=daily_goal_minutes,
        daily_goal_xp=daily_goal_minutes * services.XP_PER_MINUTE,
        skill_stats=skill_stats,
        recent_activity=recent_activity,
        weekly_xp=weekly_xp,
        review=schemas.ReviewStats(**services.review_stats(db, user.id)),
    )


@router.get("/courses", response_model=list[schemas.CourseProgressOut])
def course_progress(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    lang_ids = [
        enrollment.language_id
        for enrollment in db.execute(
            select(models.Enrollment).where(models.Enrollment.user_id == user.id)
        ).scalars().all()
    ]
    if not lang_ids:
        return []
    courses = db.execute(
        select(models.Course)
        .where(models.Course.language_id.in_(lang_ids), models.Course.published.is_(True))
        .order_by(models.Course.language_id, models.Course.order_index)
    ).scalars().all()

    out: list[schemas.CourseProgressOut] = []
    for course in courses:
        summary = viewutils.course_to_summary(db, course, user)
        lesson_ids = [lesson.id for lesson in course.lessons]
        avg = 0
        if lesson_ids:
            rows = db.execute(
                select(models.LessonProgress.score).where(
                    models.LessonProgress.user_id == user.id,
                    models.LessonProgress.lesson_id.in_(lesson_ids),
                    models.LessonProgress.status == "completed",
                )
            ).scalars().all()
            avg = round(sum(rows) / len(rows)) if rows else 0
        out.append(
            schemas.CourseProgressOut(
                course=summary,
                total_lessons=summary.lesson_count,
                completed_lessons=summary.completed_lessons,
                progress_percent=summary.progress_percent,
                avg_score=avg,
            )
        )
    return out
