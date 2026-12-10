from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas, services
from ..database import get_db
from ..deps import get_current_user
from ..limits import limit_writes

router = APIRouter(prefix="/api/community", tags=["community"])

TAGS = {"general", "milestone", "tips", "question"}


def _author(user: models.User) -> schemas.PostAuthor:
    return schemas.PostAuthor.model_validate(user)


def _serialize_post(post: models.Post, viewer: models.User, liked_ids: set[int]) -> schemas.PostOut:
    return schemas.PostOut(
        id=post.id,
        content=post.content,
        tag=post.tag,
        language_code=post.language_code,
        likes=post.likes,
        created_at=post.created_at,
        author=_author(post.author),
        mine=post.user_id == viewer.id,
        liked_by_me=post.id in liked_ids,
        comments=[
            schemas.CommentOut(
                id=comment.id,
                content=comment.content,
                created_at=comment.created_at,
                author=_author(comment.author),
            )
            for comment in post.comments
        ],
    )


@router.get("/posts", response_model=schemas.PostPage)
def list_posts(
    tag: str | None = Query(default=None),
    language: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    filters = []
    if tag and tag != "all":
        filters.append(models.Post.tag == tag)
    if language:
        filters.append(models.Post.language_code == language)

    total = int(
        db.execute(select(func.count()).select_from(models.Post).where(*filters)).scalar_one()
    )
    posts = db.execute(
        select(models.Post)
        .where(*filters)
        .order_by(models.Post.created_at.desc(), models.Post.id.desc())
        .limit(limit)
        .offset(offset)
    ).scalars().all()

    liked_ids: set[int] = set()
    if posts:
        liked_ids = {
            like.post_id
            for like in db.execute(
                select(models.PostLike).where(
                    models.PostLike.user_id == user.id,
                    models.PostLike.post_id.in_([post.id for post in posts]),
                )
            ).scalars().all()
        }
    items = [_serialize_post(post, user, liked_ids) for post in posts]
    return schemas.PostPage(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
    )


@router.post(
    "/posts",
    response_model=schemas.PostOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_writes)],
)
def create_post(
    payload: schemas.CreatePostRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = models.Post(
        user_id=user.id,
        content=payload.content.strip(),
        tag=payload.tag,
        language_code=payload.language_code,
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    services.evaluate_achievements(db, user)
    db.commit()
    return _serialize_post(post, user, set())


@router.patch("/posts/{post_id}", response_model=schemas.PostOut)
def update_post(
    post_id: int,
    payload: schemas.UpdatePostRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = db.get(models.Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own posts")
    post.content = payload.content.strip()
    db.commit()
    db.refresh(post)
    return _serialize_post(post, user, set())


@router.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = db.get(models.Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.user_id != user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own posts")
    db.delete(post)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/posts/{post_id}/like", response_model=dict, dependencies=[Depends(limit_writes)])
def toggle_like(post_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    post = db.get(models.Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    existing = db.execute(
        select(models.PostLike).where(models.PostLike.post_id == post_id, models.PostLike.user_id == user.id)
    ).scalar_one_or_none()
    if existing:
        db.delete(existing)
        post.likes = max(0, (post.likes or 0) - 1)
        liked = False
    else:
        db.add(models.PostLike(post_id=post_id, user_id=user.id))
        post.likes = (post.likes or 0) + 1
        liked = True
    db.commit()
    return {"likes": post.likes, "liked_by_me": liked}


@router.post(
    "/posts/{post_id}/comments",
    response_model=schemas.CommentOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_writes)],
)
def add_comment(
    post_id: int,
    payload: schemas.CreateCommentRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = db.get(models.Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    comment = models.Comment(post_id=post_id, user_id=user.id, content=payload.content.strip())
    db.add(comment)
    db.commit()
    db.refresh(comment)
    services.evaluate_achievements(db, user)
    db.commit()
    return schemas.CommentOut(
        id=comment.id, content=comment.content, created_at=comment.created_at, author=_author(user)
    )


@router.get("/achievements", response_model=list[schemas.AchievementProgressOut])
def achievements(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return [schemas.AchievementProgressOut(**row) for row in services.achievement_progress(db, user)]


@router.get("/leaderboard", response_model=list[schemas.LeaderboardEntry])
def leaderboard(
    limit: int = Query(default=20, ge=1, le=100),
    include_demo: bool = Query(default=True),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    stmt = select(models.User)
    if not include_demo:
        stmt = stmt.where(models.User.is_demo.is_(False))
    users = db.execute(
        stmt.order_by(models.User.xp.desc(), models.User.streak.desc(), models.User.id).limit(limit)
    ).scalars().all()
    return [
        schemas.LeaderboardEntry(
            rank=index + 1,
            user=_author(entry),
            xp=entry.xp,
            streak=entry.streak,
            is_me=(entry.id == user.id),
        )
        for index, entry in enumerate(users)
    ]
