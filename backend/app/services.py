"""Gamification helpers: XP, levels, streaks, and achievement evaluation."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models

LEVEL_TITLES = [
    "Newcomer",
    "Explorer",
    "Apprentice",
    "Communicator",
    "Conversationalist",
    "Fluent Thinker",
    "Confident Speaker",
    "Advanced Learner",
    "Proficient User",
    "Language Master",
]


def _level_threshold(level: int) -> int:
    """Cumulative XP required to reach a given level (level starts at 1)."""
    # 100 * (1 + 2 + ... + (level-1)) => quadratic-ish curve
    return 100 * (level - 1) * level // 2


def level_info(xp: int) -> dict:
    level = 1
    while _level_threshold(level + 1) <= xp and level < 99:
        level += 1
    current_base = _level_threshold(level)
    next_base = _level_threshold(level + 1)
    title = LEVEL_TITLES[min(level - 1, len(LEVEL_TITLES) - 1)]
    return {
        "level": level,
        "title": title,
        "xp_into_level": xp - current_base,
        "xp_for_level": next_base - current_base,
        "xp_to_next": max(0, next_base - xp),
    }


def touch_streak(user: models.User) -> None:
    """Update the daily streak when the user performs a learning activity."""
    today = date.today()
    if user.last_active == today:
        return
    if user.last_active == today - timedelta(days=1):
        user.streak = (user.streak or 0) + 1
    else:
        user.streak = 1
    user.last_active = today


def grant_xp(user: models.User, amount: int) -> None:
    user.xp = (user.xp or 0) + max(0, amount)


def _count(db: Session, model, *conditions) -> int:
    stmt = select(func.count()).select_from(model)
    for cond in conditions:
        stmt = stmt.where(cond)
    return int(db.execute(stmt).scalar_one())


def evaluate_achievements(db: Session, user: models.User) -> list[models.Achievement]:
    """Grant any newly earned achievements and return them."""
    earned_ids = {ua.achievement_id for ua in user.achievements}
    all_achievements = db.execute(select(models.Achievement)).scalars().all()

    completed_lessons = _count(
        db, models.LessonProgress, models.LessonProgress.user_id == user.id, models.LessonProgress.status == "completed"
    )
    correct_vocab = _count(
        db, models.Attempt, models.Attempt.user_id == user.id, models.Attempt.kind == "vocab", models.Attempt.correct.is_(True)
    )
    correct_grammar = _count(
        db, models.Attempt, models.Attempt.user_id == user.id, models.Attempt.kind == "grammar", models.Attempt.correct.is_(True)
    )
    shadow_attempts = _count(db, models.Attempt, models.Attempt.user_id == user.id, models.Attempt.kind == "shadowing")
    listen_attempts = _count(db, models.Attempt, models.Attempt.user_id == user.id, models.Attempt.kind == "listening")
    perfect = _count(
        db, models.LessonProgress, models.LessonProgress.user_id == user.id, models.LessonProgress.score == 100
    )
    posts = _count(db, models.Post, models.Post.user_id == user.id)
    comments = _count(db, models.Comment, models.Comment.user_id == user.id)
    languages = _count(db, models.Enrollment, models.Enrollment.user_id == user.id)

    metrics = {
        "lessons_completed": completed_lessons,
        "correct_vocab": correct_vocab,
        "correct_grammar": correct_grammar,
        "shadow_attempts": shadow_attempts,
        "listen_attempts": listen_attempts,
        "perfect_lessons": perfect,
        "posts": posts,
        "comments": comments,
        "languages": languages,
        "streak": user.streak or 0,
        "xp": user.xp or 0,
    }

    newly: list[models.Achievement] = []
    for ach in all_achievements:
        if ach.id in earned_ids:
            continue
        criteria = ach.criteria or {}
        metric = criteria.get("metric")
        target = criteria.get("target", 0)
        if metric and metrics.get(metric, 0) >= target:
            db.add(models.UserAchievement(user_id=user.id, achievement_id=ach.id))
            grant_xp(user, ach.xp_reward)
            newly.append(ach)
    if newly:
        db.flush()
        db.refresh(user)
    return newly
