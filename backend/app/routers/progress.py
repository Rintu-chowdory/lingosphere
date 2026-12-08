from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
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
        db.execute(
            select(func.count()).select_from(models.Attempt).where(models.Attempt.user_id == user.id)
        ).scalar_one()
    )
    total_correct = int(
        db.execute(
            select(func.count())
            .select_from(models.Attempt)
            .where(models.Attempt.user_id == user.id, models.Attempt.correct.is_(True))
        ).scalar_one()
    )
    accuracy = round(100 * total_correct / total_attempts) if total_attempts else 0

    # Skill breakdown
    skill_rows = db.execute(
        select(
            models.Attempt.kind,
            func.count(),
            func.sum(func.cast(models.Attempt.correct, models.Integer)),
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

    # Recent activity
    recent = db.execute(
        select(models.Attempt, models.Lesson, models.ContentItem)
        .join(models.Lesson, models.Lesson.id == models.Attempt.lesson_id)
        .join(models.ContentItem, models.ContentItem.id == models.Attempt.item_id)
        .where(models.Attempt.user_id == user.id)
        .order_by(models.Attempt.created_at.desc())
        .limit(8)
    ).all()
    recent_activity = [
        {
            "lesson": lesson.title,
            "kind": item.kind,
            "prompt": item.prompt,
            "correct": att.correct,
            "xp": att.score,
            "at": att.created_at.isoformat() if att.created_at else None,
        }
        for att, lesson, item in recent
    ]

    # Weekly XP (last 7 days)
    since = date.today() - timedelta(days=6)
    weekly_rows = db.execute(
        select(func.date(models.Attempt.created_at), func.sum(models.Attempt.score))
        .where(models.Attempt.user_id == user.id, func.date(models.Attempt.created_at) >= since.isoformat())
        .group_by(func.date(models.Attempt.created_at))
    ).all()
    weekly_map = {d: int(xp or 0) for d, xp in weekly_rows}
    weekly_xp = []
    for i in range(7):
        day = since + timedelta(days=i)
        weekly_xp.append({"date": day.isoformat(), "xp": weekly_map.get(day.isoformat(), 0)})

    user_out = schemas.UserOut.model_validate(user)
    return schemas.DashboardOut(
        user=user_out,
        level=info["level"],
        level_title=info["title"],
        xp_to_next=info["xp_to_next"],
        total_xp=user.xp or 0,
        streak=user.streak or 0,
        lessons_completed=lessons_completed,
        courses_enrolled=courses_enrolled,
        accuracy=accuracy,
        study_minutes=study_minutes,
        skill_stats=skill_stats,
        recent_activity=recent_activity,
        weekly_xp=weekly_xp,
    )


@router.get("/courses", response_model=list[schemas.CourseProgressOut])
def course_progress(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    lang_ids = [
        e.language_id
        for e in db.execute(select(models.Enrollment).where(models.Enrollment.user_id == user.id)).scalars().all()
    ]
    if not lang_ids:
        return []
    courses = db.execute(
        select(models.Course)
        .where(models.Course.language_id.in_(lang_ids))
        .order_by(models.Course.language_id, models.Course.order_index)
    ).scalars().all()

    out: list[schemas.CourseProgressOut] = []
    for course in courses:
        summary = viewutils.course_to_summary(db, course, user)
        lesson_ids = [l.id for l in course.lessons]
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
