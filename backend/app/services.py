"""Gamification and spaced-repetition services.

Everything that decides "how much XP is this worth" lives here so the routers
stay thin and the rules are unit-testable.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import UTC, date, datetime, timedelta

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

#: Rough XP-per-focused-minute, used only to turn the learner's minute goal into
#: a comparable XP target for the dashboard ring.
XP_PER_MINUTE = 6

#: A card is considered mastered after this many correct reviews in a row.
MASTERY_REPS = 2


def utc_now() -> datetime:
    """Naive UTC timestamp, matching how SQLite stores ``func.now()``."""
    return datetime.now(UTC).replace(tzinfo=None)


def utc_today() -> date:
    return datetime.now(UTC).date()


# ---------------------------------------------------------------------------
# Levels
# ---------------------------------------------------------------------------

def _level_threshold(level: int) -> int:
    """Cumulative XP required to reach a given level (level starts at 1)."""
    return 100 * (level - 1) * level // 2


def level_info(xp: int) -> dict:
    xp = max(0, xp or 0)
    level = 1
    while _level_threshold(level + 1) <= xp and level < 99:
        level += 1
    current_base = _level_threshold(level)
    next_base = _level_threshold(level + 1)
    span = next_base - current_base
    title = LEVEL_TITLES[min(level - 1, len(LEVEL_TITLES) - 1)]
    return {
        "level": level,
        "title": title,
        "xp_into_level": xp - current_base,
        "xp_for_level": span,
        "xp_to_next": max(0, next_base - xp),
        "progress_percent": round(100 * (xp - current_base) / span) if span else 100,
    }


# ---------------------------------------------------------------------------
# XP and streaks
# ---------------------------------------------------------------------------

def touch_streak(user: models.User, today: date | None = None) -> None:
    """Update the daily streak when the user performs a learning activity."""
    today = today or utc_today()
    if user.last_active == today:
        return
    if user.last_active == today - timedelta(days=1):
        user.streak = (user.streak or 0) + 1
    else:
        user.streak = 1
    user.last_active = today
    user.best_streak = max(user.best_streak or 0, user.streak or 0)


def grant_xp(
    db: Session,
    user: models.User,
    amount: int,
    *,
    source: str = "attempt",
    ref_id: int | None = None,
) -> int:
    """Add XP to the user and record it in the ledger (so charts stay exact)."""
    amount = max(0, int(amount))
    if amount == 0:
        return 0
    user.xp = (user.xp or 0) + amount
    db.add(models.XpEvent(user_id=user.id, amount=amount, source=source, ref_id=ref_id))
    return amount


def attempt_xp(item: models.ContentItem, card: models.ReviewCard | None, correct: bool) -> int:
    """XP for one answered activity.

    Full points the first time an item is answered correctly, a small practice
    credit afterwards. Replaying the same exercise can no longer farm XP.
    """
    if not correct:
        return 0
    first_mastery = card is None or card.mastered_at is None
    if first_mastery:
        return int(item.points or 0)
    return max(1, int(item.points or 0) // 5)


def lesson_completion_xp(lesson: models.Lesson, score: int, streak: int, repeat: bool) -> int:
    """XP for finishing a lesson. Replays only earn a small practice bonus."""
    if repeat:
        return 10
    base = round((lesson.xp_reward or 0) * (max(0, min(100, score)) / 100))
    return base + min(max(0, streak), 10)


# ---------------------------------------------------------------------------
# Grading (server side)
# ---------------------------------------------------------------------------

_NORMALISE_STRIP = re.compile(r"[^\w\s]", re.UNICODE)
_WHITESPACE = re.compile(r"\s+")

#: Activity kinds whose answer can be checked by the server.
SERVER_GRADED = {"grammar", "listening", "vocab_text"}
#: Activity kinds where the learner self-assesses.
SELF_ASSESSED = {"vocab", "shadowing"}


class GradingError(ValueError):
    """The submitted answer cannot be graded for this activity."""


def normalise(text: str) -> str:
    """Fold case, width and punctuation so text answers compare fairly."""
    folded = unicodedata.normalize("NFKC", text or "").casefold()
    folded = _NORMALISE_STRIP.sub(" ", folded)
    return _WHITESPACE.sub(" ", folded).strip()


def accepted_answers(item: models.ContentItem) -> list[str]:
    payload = item.payload or {}
    answers = [item.answer or ""]
    for extra in payload.get("accepted") or []:
        if isinstance(extra, str):
            answers.append(extra)
    if payload.get("word"):
        answers.append(str(payload["word"]))
    return [a for a in answers if a]


def grade(item: models.ContentItem, *, choice_index: int | None, text_answer: str | None, self_report: bool | None) -> bool:
    """Decide whether an answer is correct, using server-side truth."""
    payload = item.payload or {}

    if choice_index is not None:
        correct_index = payload.get("correct_index")
        if correct_index is None:
            raise GradingError("This activity is not multiple choice.")
        return int(choice_index) == int(correct_index)

    if text_answer is not None:
        candidates = {normalise(a) for a in accepted_answers(item)}
        if not candidates:
            raise GradingError("This activity has no text answer to compare against.")
        return normalise(text_answer) in candidates

    if self_report is not None and item.kind in SELF_ASSESSED:
        return bool(self_report)

    raise GradingError("Missing answer. Send choice_index, text_answer, or a self-assessment.")


# ---------------------------------------------------------------------------
# Spaced repetition (SM-2 lite)
# ---------------------------------------------------------------------------

def get_card(db: Session, user_id: int, item_id: int) -> models.ReviewCard | None:
    return db.execute(
        select(models.ReviewCard).where(
            models.ReviewCard.user_id == user_id, models.ReviewCard.item_id == item_id
        )
    ).scalar_one_or_none()


def schedule_review(
    db: Session,
    user: models.User,
    item: models.ContentItem,
    correct: bool,
    *,
    today: date | None = None,
) -> models.ReviewCard:
    """Create or advance the review card for one item and return it."""
    today = today or utc_today()
    card = get_card(db, user.id, item.id)
    if card is None:
        card = models.ReviewCard(user_id=user.id, item_id=item.id, ease=2.5, interval_days=0, reps=0, due_on=today)
        db.add(card)

    if correct:
        card.reps = (card.reps or 0) + 1
        if card.reps == 1:
            interval = 1
        elif card.reps == 2:
            interval = 3
        else:
            interval = max(1, round(max(1, card.interval_days) * card.ease))
        card.ease = min(3.0, round((card.ease or 2.5) + 0.1, 2))
        if card.mastered_at is None and card.reps >= MASTERY_REPS:
            card.mastered_at = utc_now()
    else:
        card.lapses = (card.lapses or 0) + 1
        card.reps = 0
        interval = 1
        card.ease = max(1.3, round((card.ease or 2.5) - 0.2, 2))

    card.interval_days = interval
    card.due_on = today + timedelta(days=interval)
    card.last_reviewed_at = utc_now()
    card.last_result = correct
    return card


def due_cards(db: Session, user_id: int, *, limit: int = 20, today: date | None = None) -> list[models.ReviewCard]:
    today = today or utc_today()
    return list(
        db.execute(
            select(models.ReviewCard)
            .where(models.ReviewCard.user_id == user_id, models.ReviewCard.due_on <= today)
            .order_by(models.ReviewCard.due_on, models.ReviewCard.id)
            .limit(limit)
        ).scalars().all()
    )


def review_stats(db: Session, user_id: int, *, today: date | None = None) -> dict:
    today = today or utc_today()
    total = int(
        db.execute(select(func.count()).select_from(models.ReviewCard).where(models.ReviewCard.user_id == user_id)).scalar_one()
    )
    due = int(
        db.execute(
            select(func.count())
            .select_from(models.ReviewCard)
            .where(models.ReviewCard.user_id == user_id, models.ReviewCard.due_on <= today)
        ).scalar_one()
    )
    mastered = int(
        db.execute(
            select(func.count())
            .select_from(models.ReviewCard)
            .where(models.ReviewCard.user_id == user_id, models.ReviewCard.mastered_at.is_not(None))
        ).scalar_one()
    )
    tomorrow = today + timedelta(days=1)
    upcoming = int(
        db.execute(
            select(func.count())
            .select_from(models.ReviewCard)
            .where(
                models.ReviewCard.user_id == user_id,
                models.ReviewCard.due_on > today,
                models.ReviewCard.due_on <= tomorrow + timedelta(days=7),
            )
        ).scalar_one()
    )
    return {"total": total, "due": due, "mastered": mastered, "upcoming_week": upcoming}


# ---------------------------------------------------------------------------
# Achievements
# ---------------------------------------------------------------------------

def _count(db: Session, model, *conditions) -> int:
    stmt = select(func.count()).select_from(model)
    for cond in conditions:
        stmt = stmt.where(cond)
    return int(db.execute(stmt).scalar_one())


def compute_metrics(db: Session, user: models.User) -> dict[str, int]:
    """Current value of every metric an achievement can be defined on."""
    correct_vocab = _count(
        db, models.Attempt, models.Attempt.user_id == user.id, models.Attempt.kind == "vocab", models.Attempt.correct.is_(True)
    )
    return {
        "lessons_completed": _count(
            db, models.LessonProgress, models.LessonProgress.user_id == user.id, models.LessonProgress.status == "completed"
        ),
        "correct_vocab": correct_vocab,
        "correct_grammar": _count(
            db, models.Attempt, models.Attempt.user_id == user.id, models.Attempt.kind == "grammar", models.Attempt.correct.is_(True)
        ),
        "correct_listening": _count(
            db, models.Attempt, models.Attempt.user_id == user.id, models.Attempt.kind == "listening", models.Attempt.correct.is_(True)
        ),
        "shadow_attempts": _count(db, models.Attempt, models.Attempt.user_id == user.id, models.Attempt.kind == "shadowing"),
        "listen_attempts": _count(db, models.Attempt, models.Attempt.user_id == user.id, models.Attempt.kind == "listening"),
        "perfect_lessons": _count(
            db, models.LessonProgress, models.LessonProgress.user_id == user.id, models.LessonProgress.score == 100
        ),
        "posts": _count(db, models.Post, models.Post.user_id == user.id),
        "comments": _count(db, models.Comment, models.Comment.user_id == user.id),
        "languages": _count(db, models.Enrollment, models.Enrollment.user_id == user.id),
        "reviews": _count(db, models.ReviewCard, models.ReviewCard.user_id == user.id),
        "mastered_items": _count(
            db, models.ReviewCard, models.ReviewCard.user_id == user.id, models.ReviewCard.mastered_at.is_not(None)
        ),
        "streak": user.streak or 0,
        "xp": user.xp or 0,
    }


def evaluate_achievements(db: Session, user: models.User) -> list[models.Achievement]:
    """Grant any newly earned achievements and return them."""
    earned_ids = {ua.achievement_id for ua in user.achievements}
    all_achievements = db.execute(select(models.Achievement).order_by(models.Achievement.id)).scalars().all()
    pending = [a for a in all_achievements if a.id not in earned_ids]
    if not pending:
        return []

    metrics = compute_metrics(db, user)
    newly: list[models.Achievement] = []
    for ach in pending:
        criteria = ach.criteria or {}
        metric = criteria.get("metric")
        target = criteria.get("target", 0)
        if metric and metrics.get(metric, 0) >= target:
            db.add(models.UserAchievement(user_id=user.id, achievement_id=ach.id))
            grant_xp(db, user, ach.xp_reward, source="achievement", ref_id=ach.id)
            newly.append(ach)
    if newly:
        db.flush()
        db.refresh(user)
    return newly


def achievement_progress(db: Session, user: models.User) -> list[dict]:
    """Every achievement with the learner's current progress towards it."""
    earned = {ua.achievement_id: ua.earned_at for ua in user.achievements}
    metrics = compute_metrics(db, user)
    rows = db.execute(select(models.Achievement).order_by(models.Achievement.id)).scalars().all()
    out = []
    for ach in rows:
        criteria = ach.criteria or {}
        metric = criteria.get("metric")
        target = int(criteria.get("target", 0) or 0)
        current = int(metrics.get(metric, 0)) if metric else 0
        out.append(
            {
                "id": ach.id,
                "code": ach.code,
                "title": ach.title,
                "description": ach.description,
                "icon": ach.icon,
                "tier": ach.tier,
                "xp_reward": ach.xp_reward,
                "metric": metric,
                "target": target,
                "progress": min(current, target) if target else current,
                "progress_percent": round(100 * min(current, target) / target) if target else (100 if ach.id in earned else 0),
                "earned": ach.id in earned,
                "earned_at": earned[ach.id].isoformat() if ach.id in earned else None,
            }
        )
    return out
