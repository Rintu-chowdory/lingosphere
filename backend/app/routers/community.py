from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas, services
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/community", tags=["community"])


def _author(user: models.User) -> schemas.PostAuthor:
    return schemas.PostAuthor(id=user.id, username=user.username, display_name=user.display_name, avatar=user.avatar)


def _serialize_post(post: models.Post, me: models.User | None, liked_ids: set[int]) -> schemas.PostOut:
    return schemas.PostOut(
        id=post.id,
        content=post.content,
        tag=post.tag,
        language_code=post.language_code,
        likes=post.likes,
        created_at=post.created_at,
        author=_author(post.author),
        liked_by_me=post.id in liked_ids,
        comments=[
            schemas.CommentOut(
                id=c.id,
                content=c.content,
                created_at=c.created_at,
                author=_author(c.author),
            )
            for c in post.comments
        ],
    )


@router.get("/posts", response_model=list[schemas.PostOut])
def list_posts(
    tag: str | None = Query(default=None),
    language: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    stmt = select(models.Post)
    if tag and tag != "all":
        stmt = stmt.where(models.Post.tag == tag)
    if language:
        stmt = stmt.where(models.Post.language_code == language)
    stmt = stmt.order_by(models.Post.created_at.desc()).limit(60)
    posts = db.execute(stmt).scalars().all()

    liked_ids: set[int] = set()
    if posts:
        liked_ids = {
            pl.post_id
            for pl in db.execute(
                select(models.PostLike).where(
                    models.PostLike.user_id == user.id,
                    models.PostLike.post_id.in_([p.id for p in posts]),
                )
            ).scalars().all()
        }
    return [_serialize_post(p, user, liked_ids) for p in posts]


@router.post("/posts", response_model=schemas.PostOut, status_code=201)
def create_post(
    payload: schemas.CreatePostRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = models.Post(
        user_id=user.id,
        content=payload.content,
        tag=payload.tag,
        language_code=payload.language_code,
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    services.evaluate_achievements(db, user)
    db.commit()
    return _serialize_post(post, user, set())


@router.post("/posts/{post_id}/like", response_model=dict)
def toggle_like(post_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    post = db.get(models.Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    existing = db.execute(
        select(models.PostLike).where(models.PostLike.post_id == post_id, models.PostLike.user_id == user.id)
    ).scalar_one_or_none()
    if existing:
        db.delete(existing)
        post.likes = max(0, post.likes - 1)
        liked = False
    else:
        db.add(models.PostLike(post_id=post_id, user_id=user.id))
        post.likes += 1
        liked = True
    db.commit()
    return {"likes": post.likes, "liked_by_me": liked}


@router.post("/posts/{post_id}/comments", response_model=schemas.CommentOut, status_code=201)
def add_comment(
    post_id: int,
    payload: schemas.CreateCommentRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = db.get(models.Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    comment = models.Comment(post_id=post_id, user_id=user.id, content=payload.content)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    services.evaluate_achievements(db, user)
    db.commit()
    return schemas.CommentOut(
        id=comment.id, content=comment.content, created_at=comment.created_at, author=_author(user)
    )


@router.get("/achievements", response_model=list[dict])
def achievements(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    earned = {
        ua.achievement_id: ua.earned_at
        for ua in db.execute(select(models.UserAchievement).where(models.UserAchievement.user_id == user.id)).scalars().all()
    }
    all_a = db.execute(select(models.Achievement).order_by(models.Achievement.id)).scalars().all()
    return [
        {
            **schemas.AchievementOut.model_validate(a).model_dump(),
            "earned": a.id in earned,
            "earned_at": earned[a.id].isoformat() if a.id in earned else None,
        }
        for a in all_a
    ]


@router.get("/leaderboard", response_model=list[schemas.LeaderboardEntry])
def leaderboard(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    users = db.execute(select(models.User).order_by(models.User.xp.desc(), models.User.streak.desc()).limit(20)).scalars().all()
    return [
        schemas.LeaderboardEntry(
            rank=i + 1,
            user=_author(u),
            xp=u.xp,
            streak=u.streak,
            is_me=(u.id == user.id),
        )
        for i, u in enumerate(users)
    ]
