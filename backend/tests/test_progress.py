from __future__ import annotations

from datetime import timedelta

from app import models, services
from app.database import SessionLocal


def _correct_index(item_id: int) -> int:
    with SessionLocal() as db:
        return int(db.get(models.ContentItem, item_id).payload["correct_index"])


def _lesson(client, headers) -> dict:
    course = client.get("/api/courses", params={"language": "ja"}, headers=headers).json()[0]
    detail = client.get(f"/api/courses/{course['id']}", headers=headers).json()
    return client.get(f"/api/lessons/{detail['lessons'][0]['id']}", headers=headers).json()


def test_dashboard_shape(client, auth):
    dash = client.get("/api/progress/dashboard", headers=auth).json()
    for key in (
        "user",
        "level",
        "level_title",
        "level_progress",
        "xp_to_next",
        "total_xp",
        "streak",
        "best_streak",
        "lessons_completed",
        "courses_enrolled",
        "accuracy",
        "study_minutes",
        "today_xp",
        "today_lessons",
        "daily_goal_minutes",
        "daily_goal_xp",
        "skill_stats",
        "recent_activity",
        "weekly_xp",
        "review",
    ):
        assert key in dash, key


def test_weekly_xp_always_has_seven_days(client, auth):
    weekly = client.get("/api/progress/dashboard", headers=auth).json()["weekly_xp"]
    assert len(weekly) == 7
    assert weekly[-1]["date"] == services.utc_today().isoformat()
    dates = [day["date"] for day in weekly]
    assert dates == sorted(dates)


def test_demo_dashboard_has_real_activity(client, auth):
    dash = client.get("/api/progress/dashboard", headers=auth).json()
    assert dash["lessons_completed"] >= 3
    assert dash["accuracy"] > 0
    assert sum(day["xp"] for day in dash["weekly_xp"]) > 0
    assert dash["review"]["total"] > 0


def test_today_xp_reflects_attempts(client, new_user):
    headers, _ = new_user("today")
    before = client.get("/api/progress/dashboard", headers=headers).json()["today_xp"]
    assert before == 0

    lesson = _lesson(client, headers)
    grammar = next(item for item in lesson["items"] if item["kind"] == "grammar")
    client.post(
        "/api/learning/attempt",
        headers=headers,
        json={"item_id": grammar["id"], "choice_index": _correct_index(grammar["id"])},
    )

    after = client.get("/api/progress/dashboard", headers=headers).json()["today_xp"]
    assert after == grammar["points"]


def test_today_lessons_counts_completions(client, new_user):
    headers, _ = new_user("todaylesson")
    lesson = _lesson(client, headers)
    client.post(f"/api/learning/lessons/{lesson['id']}/complete", headers=headers, json={"score": 100})
    dash = client.get("/api/progress/dashboard", headers=headers).json()
    assert dash["today_lessons"] == 1
    assert dash["lessons_completed"] == 1


def test_skill_stats_are_sorted_by_volume(client, auth):
    stats = client.get("/api/progress/dashboard", headers=auth).json()["skill_stats"]
    attempts = [stat["attempts"] for stat in stats]
    assert attempts == sorted(attempts, reverse=True)


def test_course_progress_covers_enrolled_languages(client, auth):
    rows = client.get("/api/progress/courses", headers=auth).json()
    assert rows
    assert all(row["total_lessons"] >= row["completed_lessons"] for row in rows)
    assert all(0 <= row["progress_percent"] <= 100 for row in rows)


def test_course_progress_empty_without_enrollments(client, new_user):
    headers, _ = new_user("noenroll")
    languages = client.get("/api/languages").json()
    for enrollment in client.get("/api/enrollments", headers=headers).json():
        client.delete(f"/api/enrollments/{enrollment['language']['id']}", headers=headers)
    assert client.get("/api/progress/courses", headers=headers).json() == []
    assert languages


def test_daily_goal_comes_from_the_enrollment(client, new_user):
    headers, _ = new_user("goal")
    language_id = client.get("/api/enrollments", headers=headers).json()[0]["language"]["id"]
    client.post(
        "/api/enrollments",
        headers=headers,
        json={"language_id": language_id, "daily_goal_minutes": 40},
    )
    dash = client.get("/api/progress/dashboard", headers=headers).json()
    assert dash["daily_goal_minutes"] == 40
    assert dash["daily_goal_xp"] == 40 * services.XP_PER_MINUTE


def test_recommendations_prioritise_due_reviews(client, auth):
    body = client.get("/api/recommendations", headers=auth).json()
    assert body["review_due"] >= 1
    assert "review" in body["headline"].lower()
    assert body["recommended"]


def test_recommendations_for_a_fresh_learner(client, new_user):
    headers, _ = new_user("fresh")
    body = client.get("/api/recommendations", headers=headers).json()
    assert body["review_due"] == 0
    assert body["recommended"]
    assert body["suggested_language"] is not None


def _lesson_by_skill(client, headers, skill: str) -> dict:
    courses = client.get("/api/courses", params={"language": "ja"}, headers=headers).json()
    detail = client.get(f"/api/courses/{courses[0]['id']}", headers=headers).json()
    lesson = next(item for item in detail["lessons"] if item["skill"] == skill)
    return client.get(f"/api/lessons/{lesson['id']}", headers=headers).json()


def test_weakest_skill_drives_focus(client, new_user):
    headers, _ = new_user("focus")
    grammar = _lesson_by_skill(client, headers, "grammar")["items"]
    vocab = _lesson_by_skill(client, headers, "vocab")["items"]
    assert len(grammar) >= 3 and len(vocab) >= 3
    # Three wrong grammar answers, three right vocab answers.
    for item in grammar[:3]:
        client.post(
            "/api/learning/attempt",
            headers=headers,
            json={"item_id": item["id"], "choice_index": (_correct_index(item["id"]) + 1) % 2},
        )
    for item in vocab[:3]:
        client.post("/api/learning/attempt", headers=headers, json={"item_id": item["id"], "correct": True})

    body = client.get("/api/recommendations", headers=headers).json()
    assert body["focus_skill"] == "grammar"


def test_achievement_progress_reports_targets(client, auth):
    rows = client.get("/api/community/achievements", headers=auth).json()
    assert rows
    for row in rows:
        assert 0 <= row["progress_percent"] <= 100
        assert row["target"] >= 1
    assert any(row["earned"] for row in rows)


def test_xp_ledger_matches_user_total_for_new_activity(client, new_user):
    headers, _ = new_user("ledger")
    lesson = _lesson(client, headers)
    grammar = next(item for item in lesson["items"] if item["kind"] == "grammar")
    client.post(
        "/api/learning/attempt",
        headers=headers,
        json={"item_id": grammar["id"], "choice_index": _correct_index(grammar["id"])},
    )
    with SessionLocal() as db:
        user = db.query(models.User).filter(models.User.username == "learnerledger").one()
        total = sum(event.amount for event in db.query(models.XpEvent).filter(models.XpEvent.user_id == user.id))
    assert user.xp >= total  # achievements can add XP beyond the attempt ledger
    assert total == grammar["points"]


def test_streak_bonus_is_capped(client, new_user):
    headers, _ = new_user("streaky")
    with SessionLocal() as db:
        user = db.query(models.User).filter(models.User.username == "learnerstreaky").one()
        user.streak = 40
        db.commit()
    lesson = _lesson(client, headers)
    body = client.post(f"/api/learning/lessons/{lesson['id']}/complete", headers=headers, json={"score": 100}).json()
    assert body["xp_gained"] == lesson["xp_reward"] + 10


def test_dashboard_best_streak_never_drops(client, new_user):
    headers, _ = new_user("beststreak")
    with SessionLocal() as db:
        user = db.query(models.User).filter(models.User.username == "learnerbeststreak").one()
        user.streak = 12
        user.best_streak = 12
        user.last_active = services.utc_today() - timedelta(days=4)
        db.commit()
    lesson = _lesson(client, headers)
    client.post(f"/api/learning/lessons/{lesson['id']}/complete", headers=headers, json={"score": 100})
    dash = client.get("/api/progress/dashboard", headers=headers).json()
    assert dash["streak"] == 1
    assert dash["best_streak"] == 12
