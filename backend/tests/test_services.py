from __future__ import annotations

import pytest
from app import models, services


# ---------------------------------------------------------------- level curve
def test_level_info_starts_at_one():
    info = services.level_info(0)
    assert info["level"] == 1
    assert info["title"] == "Newcomer"
    assert info["xp_to_next"] == 100
    assert info["progress_percent"] == 0


def test_level_info_advances_with_xp():
    assert services.level_info(100)["level"] == 2
    assert services.level_info(299)["level"] == 2
    assert services.level_info(300)["level"] == 3


def test_level_info_never_negative():
    info = services.level_info(-50)
    assert info["level"] == 1
    assert info["progress_percent"] == 0


def test_level_titles_cover_high_levels():
    info = services.level_info(10**6)
    assert info["title"] == services.LEVEL_TITLES[-1]


# ---------------------------------------------------------------- xp rules
def _item(points=15):
    return models.ContentItem(id=1, kind="grammar", points=points)


def test_attempt_xp_full_points_on_first_mastery():
    assert services.attempt_xp(_item(15), None, True) == 15


def test_attempt_xp_practice_credit_after_mastery():
    card = models.ReviewCard(id=1, item_id=1, mastered_at=services.utc_now())
    assert services.attempt_xp(_item(15), card, True) == 3


def test_attempt_xp_zero_when_wrong():
    assert services.attempt_xp(_item(15), None, False) == 0


def test_lesson_completion_xp_scales_with_score_and_streak():
    lesson = models.Lesson(id=1, xp_reward=50)
    assert services.lesson_completion_xp(lesson, 100, 4, repeat=False) == 54
    assert services.lesson_completion_xp(lesson, 50, 0, repeat=False) == 25


def test_lesson_replay_is_capped():
    lesson = models.Lesson(id=1, xp_reward=50)
    assert services.lesson_completion_xp(lesson, 100, 20, repeat=True) == 10


# ---------------------------------------------------------------- normalise
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  Hello, World! ", "hello world"),
        ("ＣＡＴ", "cat"),
        ("ありがとう。", "ありがとう"),
        ("¿Cómo estás?", "cómo estás"),
    ],
)
def test_normalise(raw, expected):
    assert services.normalise(raw) == expected


# ---------------------------------------------------------------- grading
def test_grade_multiple_choice():
    item = models.ContentItem(id=1, kind="grammar", answer="b", payload={"correct_index": 1})
    assert services.grade(item, choice_index=1, text_answer=None, self_report=None) is True
    assert services.grade(item, choice_index=0, text_answer=None, self_report=None) is False


def test_grade_rejects_choice_for_non_choice_item():
    item = models.ContentItem(id=1, kind="shadowing", answer="hi", payload={})
    with pytest.raises(services.GradingError):
        services.grade(item, choice_index=0, text_answer=None, self_report=None)


def test_grade_text_answer_accepts_alternatives():
    item = models.ContentItem(
        id=1, kind="vocab", answer="thank you", payload={"accepted": ["thanks", "thank you very much"]}
    )
    assert services.grade(item, choice_index=None, text_answer="Thanks!", self_report=None) is True
    assert services.grade(item, choice_index=None, text_answer="goodbye", self_report=None) is False


def test_grade_self_report_only_for_self_assessed_kinds():
    shadow = models.ContentItem(id=1, kind="shadowing", answer="hi", payload={})
    assert services.grade(shadow, choice_index=None, text_answer=None, self_report=True) is True

    grammar = models.ContentItem(id=2, kind="grammar", answer="x", payload={"correct_index": 0})
    with pytest.raises(services.GradingError):
        services.grade(grammar, choice_index=None, text_answer=None, self_report=True)


def test_grade_without_any_answer_is_an_error():
    item = models.ContentItem(id=1, kind="vocab", answer="hi", payload={})
    with pytest.raises(services.GradingError):
        services.grade(item, choice_index=None, text_answer=None, self_report=None)


# ---------------------------------------------------------------- streaks
def test_touch_streak_increments_on_consecutive_days():
    from datetime import timedelta

    today = services.utc_today()
    user = models.User(id=1, streak=3, last_active=today - timedelta(days=1))
    services.touch_streak(user, today)
    assert user.streak == 4
    assert user.best_streak == 4
    assert user.last_active == today


def test_touch_streak_resets_after_a_gap():
    from datetime import timedelta

    today = services.utc_today()
    user = models.User(id=1, streak=9, best_streak=12, last_active=today - timedelta(days=5))
    services.touch_streak(user, today)
    assert user.streak == 1
    assert user.best_streak == 12


def test_touch_streak_is_idempotent_within_a_day():
    today = services.utc_today()
    user = models.User(id=1, streak=5, last_active=today)
    services.touch_streak(user, today)
    assert user.streak == 5
