from __future__ import annotations


def test_languages_are_seeded(client):
    languages = client.get("/api/languages").json()
    codes = {lang["code"] for lang in languages}
    assert {"ja", "ko", "zh", "es", "fr", "de", "en"} <= codes
    assert len(languages) >= 7


def test_courses_are_seeded_with_counts(client):
    courses = client.get("/api/courses").json()
    assert len(courses) >= 9
    assert all(course["lesson_count"] > 0 for course in courses)
    assert all(course["language"]["code"] for course in courses)


def test_courses_filter_by_language_and_level(client):
    japanese = client.get("/api/courses", params={"language": "ja"}).json()
    assert japanese and all(course["language"]["code"] == "ja" for course in japanese)

    a1 = client.get("/api/courses", params={"level": "a1"}).json()
    assert a1 and all(course["level"] == "A1" for course in a1)


def test_courses_search(client):
    results = client.get("/api/courses", params={"q": "japanese"}).json()
    assert results
    assert any("Japanese" in course["title"] for course in results)
    assert client.get("/api/courses", params={"q": "zzzz-not-a-course"}).json() == []


def test_courses_filter_by_skill(client):
    results = client.get("/api/courses", params={"skill": "listening"}).json()
    assert results


def test_course_detail_is_typed_and_ordered(client):
    course_id = client.get("/api/courses", params={"language": "ja"}).json()[0]["id"]
    body = client.get(f"/api/courses/{course_id}").json()
    assert set(body) == {"course", "lessons"}
    indexes = [lesson["order_index"] for lesson in body["lessons"]]
    assert indexes == sorted(indexes)


def test_missing_course_returns_404(client):
    assert client.get("/api/courses/99999").status_code == 404


def test_lesson_detail_includes_items(client):
    course_id = client.get("/api/courses", params={"language": "ja"}).json()[0]["id"]
    lesson_id = client.get(f"/api/courses/{course_id}").json()["lessons"][0]["id"]
    lesson = client.get(f"/api/lessons/{lesson_id}").json()
    assert lesson["items"]
    assert lesson["course"]["id"] == course_id
    assert {"vocab", "grammar", "listening", "shadowing"} & {item["kind"] for item in lesson["items"]}


def test_lesson_progress_is_per_user(client, new_user, auth):
    headers, _ = new_user("catalog")
    ja_course = client.get("/api/courses", params={"language": "ja"}).json()[0]
    lesson_id = client.get(f"/api/courses/{ja_course['id']}").json()["lessons"][0]["id"]
    anonymous = client.get(f"/api/lessons/{lesson_id}").json()
    assert anonymous["status"] == "not_started"

    fresh = client.get(f"/api/lessons/{lesson_id}", headers=headers).json()
    assert fresh["status"] == "not_started"

    demo = client.get(f"/api/lessons/{lesson_id}", headers=auth).json()
    assert demo["status"] == "completed"


def test_enrollment_lifecycle(client, new_user):
    headers, _ = new_user("enroll")
    languages = client.get("/api/languages").json()
    korean = next(lang for lang in languages if lang["code"] == "ko")

    created = client.post(
        "/api/enrollments",
        headers=headers,
        json={"language_id": korean["id"], "current_level": "A1", "target_level": "B2", "daily_goal_minutes": 25},
    )
    assert created.status_code == 201
    assert created.json()["daily_goal_minutes"] == 25

    updated = client.post(
        "/api/enrollments",
        headers=headers,
        json={"language_id": korean["id"], "current_level": "a2", "target_level": "c1", "daily_goal_minutes": 10},
    )
    assert updated.status_code == 201
    assert updated.json()["current_level"] == "A2"

    listed = client.get("/api/enrollments", headers=headers).json()
    assert any(enrollment["language"]["code"] == "ko" for enrollment in listed)

    assert client.delete(f"/api/enrollments/{korean['id']}", headers=headers).status_code == 204
    remaining = client.get("/api/enrollments", headers=headers).json()
    assert all(enrollment["language"]["code"] != "ko" for enrollment in remaining)


def test_enrollment_validates_goal_bounds(client, new_user):
    headers, _ = new_user("goals")
    language_id = client.get("/api/languages").json()[0]["id"]
    response = client.post(
        "/api/enrollments",
        headers=headers,
        json={"language_id": language_id, "daily_goal_minutes": 1},
    )
    assert response.status_code == 422


def test_enroll_unknown_language(client, new_user):
    headers, _ = new_user("nolanguage")
    response = client.post("/api/enrollments", headers=headers, json={"language_id": 424242})
    assert response.status_code == 404


def test_new_users_are_auto_enrolled(client, new_user):
    headers, _ = new_user("autoenroll")
    enrollments = client.get("/api/enrollments", headers=headers).json()
    assert len(enrollments) == 1
    assert enrollments[0]["language"]["code"] == "ja"
