from __future__ import annotations


def _create_post(client, headers, content="Day one of Korean!", tag="general", language="ko"):
    response = client.post(
        "/api/community/posts",
        headers=headers,
        json={"content": content, "tag": tag, "language_code": language},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_feed_is_paginated(client, auth):
    page = client.get("/api/community/posts", params={"limit": 2}, headers=auth).json()
    assert set(page) == {"items", "total", "limit", "offset", "has_more"}
    assert len(page["items"]) <= 2
    assert page["has_more"] is True

    rest = client.get("/api/community/posts", params={"limit": 2, "offset": 2}, headers=auth).json()
    assert not ({post["id"] for post in page["items"]} & {post["id"] for post in rest["items"]})


def test_feed_is_newest_first(client, auth):
    posts = client.get("/api/community/posts", headers=auth).json()["items"]
    timestamps = [post["created_at"] for post in posts]
    assert timestamps == sorted(timestamps, reverse=True)


def test_feed_filters_by_tag(client, auth):
    posts = client.get("/api/community/posts", params={"tag": "tips"}, headers=auth).json()["items"]
    assert posts
    assert all(post["tag"] == "tips" for post in posts)


def test_create_post_marks_it_as_mine(client, new_user):
    headers, payload = new_user("poster")
    post = _create_post(client, headers, content="First post from a brand new learner")
    assert post["mine"] is True
    assert post["author"]["username"] == payload["username"]


def test_post_rejects_unknown_tag(client, auth):
    response = client.post(
        "/api/community/posts", headers=auth, json={"content": "hello", "tag": "spam", "language_code": ""}
    )
    assert response.status_code == 422


def test_post_rejects_empty_content(client, auth):
    response = client.post("/api/community/posts", headers=auth, json={"content": "", "tag": "general"})
    assert response.status_code == 422


def test_edit_and_delete_own_post(client, new_user):
    headers, _ = new_user("editor")
    post = _create_post(client, headers, content="Typo here")

    edited = client.patch(f"/api/community/posts/{post['id']}", headers=headers, json={"content": "Fixed text"})
    assert edited.status_code == 200
    assert edited.json()["content"] == "Fixed text"

    assert client.delete(f"/api/community/posts/{post['id']}", headers=headers).status_code == 204
    remaining = client.get("/api/community/posts", headers=headers).json()["items"]
    assert all(item["id"] != post["id"] for item in remaining)


def test_cannot_edit_someone_elses_post(client, new_user, auth):
    other_headers, _ = new_user("intruder")
    post = _create_post(client, auth, content="Demo learner's post")
    response = client.patch(f"/api/community/posts/{post['id']}", headers=other_headers, json={"content": "hijacked"})
    assert response.status_code == 403


def test_cannot_delete_someone_elses_post(client, new_user, auth):
    other_headers, _ = new_user("intruder2")
    post = _create_post(client, auth, content="Another demo post")
    assert client.delete(f"/api/community/posts/{post['id']}", headers=other_headers).status_code == 403


def test_like_toggles(client, new_user):
    headers, _ = new_user("liker")
    post = _create_post(client, headers, content="Like me")

    first = client.post(f"/api/community/posts/{post['id']}/like", headers=headers).json()
    assert first == {"likes": 1, "liked_by_me": True}
    second = client.post(f"/api/community/posts/{post['id']}/like", headers=headers).json()
    assert second == {"likes": 0, "liked_by_me": False}


def test_comment_flow(client, new_user, auth):
    headers, payload = new_user("commenter")
    post = _create_post(client, auth, content="Comment on this")

    comment = client.post(
        f"/api/community/posts/{post['id']}/comments", headers=headers, json={"content": "Nice work!"}
    )
    assert comment.status_code == 201
    assert comment.json()["author"]["username"] == payload["username"]

    feed = client.get("/api/community/posts", headers=auth).json()["items"]
    target = next(item for item in feed if item["id"] == post["id"])
    assert any(existing["content"] == "Nice work!" for existing in target["comments"])


def test_comment_on_missing_post_is_404(client, auth):
    assert client.post("/api/community/posts/999999/comments", headers=auth, json={"content": "hi"}).status_code == 404


def test_leaderboard_is_ranked_and_flags_me(client, auth):
    rows = client.get("/api/community/leaderboard", headers=auth).json()
    assert rows
    assert [row["rank"] for row in rows] == list(range(1, len(rows) + 1))
    xp = [row["xp"] for row in rows]
    assert xp == sorted(xp, reverse=True)
    assert any(row["is_me"] for row in rows)


def test_leaderboard_can_exclude_demo_users(client, new_user):
    headers, _ = new_user("human")
    rows = client.get("/api/community/leaderboard", params={"include_demo": False}, headers=headers).json()
    assert [row["user"]["username"] for row in rows] == ["learnerhuman"]


def test_social_achievement_is_granted_for_first_post(client, new_user):
    headers, _ = new_user("social")
    _create_post(client, headers, content="Hello community")
    rows = client.get("/api/community/achievements", headers=headers).json()
    earned = {row["code"] for row in rows if row["earned"]}
    assert "social_starter" in earned
