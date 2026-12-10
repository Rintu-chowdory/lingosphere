from __future__ import annotations

from datetime import timedelta

from app import models, services
from app.database import SessionLocal


def _first_lesson(client, headers, language: str = "ja") -> dict:
    courses = client.get("/api/courses", params={"language": language}, headers=headers).json()
    detail = client.get(f"/api/courses/{courses[0]['id']}", headers=headers).json()
    return client.get(f"/api/lessons/{detail['lessons'][0]['id']}", headers=headers).json()


def _item_of_kind(lesson: dict, kind: str) -> dict:
    return next(item for item in lesson["items"] if item["kind"] == kind)


def _correct_index(item_id: int) -> int:
    """The answer key lives only in the database, never in the API payload."""
    with SessionLocal() as db:
        return int(db.get(models.ContentItem, item_id).payload["correct_index"])


def _card(item_id: int, username: str) -> models.ReviewCard:
    with SessionLocal() as db:
        user = db.query(models.User).filter(models.User.username == username).one()
        return (
            db.query(models.ReviewCard)
            .filter(models.ReviewCard.item_id == item_id, models.ReviewCard.user_id == user.id)
            .one()
        )


def test_grammar_is_graded_on_the_server(client, new_user):
    headers, _ = new_user("grade")
    lesson = _first_lesson(client, headers)
    grammar = _item_of_kind(lesson, "grammar")
    correct_index = _correct_index(grammar["id"])

    right = client.post(
        "/api/learning/attempt", headers=headers, json={"item_id": grammar["id"], "choice_index": correct_index}
    )
    assert right.status_code == 200
    assert right.json()["correct"] is True
    assert right.json()["xp_gained"] == grammar["points"]
    assert right.json()["answer"]  # revealed only after grading

    wrong_index = (correct_index + 1) % len(grammar["payload"]["options"])
    wrong = client.post(
        "/api/learning/attempt", headers=headers, json={"item_id": grammar["id"], "choice_index": wrong_index}
    )
    assert wrong.json()["correct"] is False
    assert wrong.json()["xp_gained"] == 0


def test_client_cannot_self_declare_quiz_correctness(client, new_user):
    headers, _ = new_user("cheat")
    lesson = _first_lesson(client, headers)
    grammar = _item_of_kind(lesson, "grammar")
    response = client.post("/api/learning/attempt", headers=headers, json={"item_id": grammar["id"], "correct": True})
    assert response.status_code == 400
    assert "choice_index" in response.json()["detail"]


def test_vocabulary_self_assessment_is_allowed(client, new_user):
    headers, _ = new_user("vocab")
    lesson = _first_lesson(client, headers)
    vocab = _item_of_kind(lesson, "vocab")
    response = client.post("/api/learning/attempt", headers=headers, json={"item_id": vocab["id"], "correct": True})
    assert response.status_code == 200
    assert response.json()["correct"] is True


def test_text_answers_are_graded_against_the_answer_set(client, new_user):
    headers, payload = new_user("text")
    with SessionLocal() as db:
        lesson = db.query(models.Lesson).filter(models.Lesson.id == 1).one()
        item = models.ContentItem(
            lesson_id=lesson.id,
            kind="vocab",
            order_index=99,
            prompt="Translate: thank you",
            answer="thank you",
            explanation="Polite gratitude.",
            payload={"accepted": ["thanks"]},
            points=10,
        )
        db.add(item)
        db.commit()
        item_id = item.id

    accepted = client.post(
        "/api/learning/attempt", headers=headers, json={"item_id": item_id, "text_answer": "  Thanks! "}
    )
    assert accepted.status_code == 200
    assert accepted.json()["correct"] is True

    rejected = client.post("/api/learning/attempt", headers=headers, json={"item_id": item_id, "text_answer": "sorry"})
    assert rejected.json()["correct"] is False


def test_attempt_on_unknown_item_is_404(client, new_user):
    headers, _ = new_user("missing")
    assert client.post("/api/learning/attempt", headers=headers, json={"item_id": 987654, "choice_index": 0}).status_code == 404


def test_replaying_a_mastered_item_earns_practice_credit_only(client, new_user):
    headers, _ = new_user("farm")
    lesson = _first_lesson(client, headers)
    grammar = _item_of_kind(lesson, "grammar")
    correct_index = _correct_index(grammar["id"])
    body = {"item_id": grammar["id"], "choice_index": correct_index}

    first = client.post("/api/learning/attempt", headers=headers, json=body).json()
    assert first["xp_gained"] == grammar["points"]

    # Force the card into "mastered" state, as two correct reviews would.
    with SessionLocal() as db:
        card = db.query(models.ReviewCard).filter(
            models.ReviewCard.item_id == grammar["id"],
            models.ReviewCard.user_id == _card(grammar["id"], "learnerfarm").user_id,
        ).one()
        card.mastered_at = services.utc_now()
        card.reps = 2
        db.commit()

    second = client.post("/api/learning/attempt", headers=headers, json=body).json()
    assert second["xp_gained"] == max(1, grammar["points"] // 5)
    assert second["total_xp"] < first["total_xp"] + grammar["points"]


def test_attempt_schedules_a_review_card(client, new_user):
    headers, _ = new_user("srs")
    lesson = _first_lesson(client, headers)
    grammar = _item_of_kind(lesson, "grammar")
    response = client.post(
        "/api/learning/attempt",
        headers=headers,
        json={"item_id": grammar["id"], "choice_index": _correct_index(grammar["id"])},
    ).json()
    review = response["review"]
    assert review["interval_days"] == 1
    assert review["due_on"] == (services.utc_today() + timedelta(days=1)).isoformat()
    assert review["mastered"] is False


def test_wrong_answer_resets_the_interval(client, new_user):
    headers, _ = new_user("lapse")
    lesson = _first_lesson(client, headers)
    grammar = _item_of_kind(lesson, "grammar")
    correct_index = _correct_index(grammar["id"])

    client.post("/api/learning/attempt", headers=headers, json={"item_id": grammar["id"], "choice_index": correct_index})
    with SessionLocal() as db:
        card = db.query(models.ReviewCard).filter(
            models.ReviewCard.item_id == grammar["id"],
            models.ReviewCard.user_id == _card(grammar["id"], "learnerlapse").user_id,
        ).one()
        card.interval_days = 21
        card.ease = 2.8
        card.reps = 4
        db.commit()

    response = client.post(
        "/api/learning/attempt",
        headers=headers,
        json={"item_id": grammar["id"], "choice_index": (correct_index + 1) % 2},
    ).json()
    assert response["review"]["interval_days"] == 1
    assert response["review"]["reps"] == 0
    assert response["review"]["ease"] < 2.8


def test_review_queue_lists_due_cards_only(client, new_user):
    headers, _ = new_user("queue")
    lesson = _first_lesson(client, headers)
    grammar = _item_of_kind(lesson, "grammar")
    client.post(
        "/api/learning/attempt",
        headers=headers,
        json={"item_id": grammar["id"], "choice_index": _correct_index(grammar["id"])},
    )

    queue = client.get("/api/learning/review", headers=headers).json()
    assert queue["stats"]["total"] == 1
    assert queue["stats"]["due"] == 0  # scheduled for tomorrow

    with SessionLocal() as db:
        card = db.query(models.ReviewCard).filter(
            models.ReviewCard.item_id == grammar["id"],
            models.ReviewCard.user_id == _card(grammar["id"], "learnerqueue").user_id,
        ).one()
        card.due_on = services.utc_today()
        db.commit()

    queue = client.get("/api/learning/review", headers=headers).json()
    assert queue["stats"]["due"] == 1
    assert queue["due"][0]["item"]["id"] == grammar["id"]
    assert queue["due"][0]["lesson"]["id"] == lesson["id"]
    assert queue["due"][0]["course"]["id"] == lesson["course_id"]


def test_review_queue_limit_is_validated(client, new_user):
    headers, _ = new_user("limits")
    assert client.get("/api/learning/review", params={"limit": 0}, headers=headers).status_code == 422
    assert client.get("/api/learning/review", params={"limit": 500}, headers=headers).status_code == 422


def test_lesson_completion_awards_xp_once(client, new_user):
    headers, _ = new_user("complete")
    lesson = _first_lesson(client, headers)

    first = client.post(f"/api/learning/lessons/{lesson['id']}/complete", headers=headers, json={"score": 100})
    assert first.status_code == 200
    assert first.json()["first_completion"] is True
    assert first.json()["xp_gained"] >= lesson["xp_reward"]
    assert first.json()["status"] == "completed"

    second = client.post(f"/api/learning/lessons/{lesson['id']}/complete", headers=headers, json={"score": 100})
    assert second.json()["first_completion"] is False
    assert second.json()["xp_gained"] == 10


def test_lesson_completion_keeps_the_best_score(client, new_user):
    headers, _ = new_user("best")
    lesson = _first_lesson(client, headers)
    client.post(f"/api/learning/lessons/{lesson['id']}/complete", headers=headers, json={"score": 90})
    body = client.post(f"/api/learning/lessons/{lesson['id']}/complete", headers=headers, json={"score": 40}).json()
    assert body["score"] == 90


def test_completion_points_at_the_next_lesson(client, new_user):
    headers, _ = new_user("next")
    course = client.get("/api/courses", params={"language": "ja"}, headers=headers).json()[0]
    lessons = client.get(f"/api/courses/{course['id']}", headers=headers).json()["lessons"]
    assert len(lessons) > 1
    body = client.post(f"/api/learning/lessons/{lessons[0]['id']}/complete", headers=headers, json={"score": 80}).json()
    assert body["next_lesson_id"] == lessons[1]["id"]


def test_completion_rejects_out_of_range_scores(client, new_user):
    headers, _ = new_user("range")
    lesson = _first_lesson(client, headers)
    assert client.post(f"/api/learning/lessons/{lesson['id']}/complete", headers=headers, json={"score": 101}).status_code == 422


def test_first_lesson_achievement_is_granted(client, new_user):
    headers, _ = new_user("badge")
    lesson = _first_lesson(client, headers)
    body = client.post(f"/api/learning/lessons/{lesson['id']}/complete", headers=headers, json={"score": 100}).json()
    codes = {achievement["code"] for achievement in body["new_achievements"]}
    assert "first_lesson" in codes
    assert "perfect_lesson" in codes


def test_answer_key_is_not_sent_to_the_client(client, new_user):
    headers, _ = new_user("withhold")
    lesson = _first_lesson(client, headers)
    grammar = _item_of_kind(lesson, "grammar")
    listening = _item_of_kind(lesson, "listening")

    assert "correct_index" not in grammar["payload"]
    assert grammar["answer"] == ""
    assert grammar["explanation"] == ""

    assert "correct_index" not in listening["payload"]
    assert "transcript" not in listening["payload"]
    assert listening["answer"] == ""


def test_answer_is_revealed_after_grading(client, new_user):
    headers, _ = new_user("reveal")
    lesson = _first_lesson(client, headers)
    grammar = _item_of_kind(lesson, "grammar")
    body = client.post(
        "/api/learning/attempt",
        headers=headers,
        json={"item_id": grammar["id"], "choice_index": _correct_index(grammar["id"])},
    ).json()
    assert body["answer"]
    assert body["explanation"]
