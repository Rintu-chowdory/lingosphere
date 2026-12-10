from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user
from ..limits import limit_auth
from ..security import (
    create_access_token,
    hash_password,
    needs_rehash,
    password_problem,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _public_user(user: models.User) -> schemas.UserOut:
    return schemas.UserOut.model_validate(user)


@router.post(
    "/register",
    response_model=schemas.AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_auth)],
)
def register(payload: schemas.RegisterRequest, db: Session = Depends(get_db)):
    problem = password_problem(payload.password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)

    email = payload.email.lower().strip()
    username = payload.username.strip()
    existing = db.execute(
        select(models.User).where(
            or_(func.lower(models.User.email) == email, func.lower(models.User.username) == username.lower())
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Email or username already in use")

    user = models.User(
        email=email,
        username=username,
        password_hash=hash_password(payload.password),
        display_name=(payload.display_name or username).strip() or username,
        avatar=payload.avatar or "🙂",
        native_language=payload.native_language or "en",
    )
    db.add(user)
    db.flush()

    # Every new learner starts enrolled in the flagship course family, falling
    # back to the first active language if Japanese ever gets retired.
    language = db.execute(
        select(models.Language).where(models.Language.code == "ja", models.Language.is_active.is_(True))
    ).scalar_one_or_none()
    if language is None:
        language = db.execute(
            select(models.Language)
            .where(models.Language.is_active.is_(True))
            .order_by(models.Language.order_index)
        ).scalars().first()
    if language is not None:
        db.add(models.Enrollment(user_id=user.id, language_id=language.id, current_level="A1", target_level="B1"))

    db.commit()
    db.refresh(user)
    return schemas.AuthResponse(token=create_access_token(user.id), user=_public_user(user))


@router.post("/login", response_model=schemas.AuthResponse, dependencies=[Depends(limit_auth)])
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    ident = payload.identifier.strip()
    user = db.execute(
        select(models.User).where(
            or_(func.lower(models.User.email) == ident.lower(), func.lower(models.User.username) == ident.lower())
        )
    ).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Transparently upgrade hashes created with older/weaker parameters.
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.commit()

    return schemas.AuthResponse(token=create_access_token(user.id), user=_public_user(user))


@router.get("/me", response_model=schemas.UserOut)
def me(user: models.User = Depends(get_current_user)):
    return _public_user(user)


@router.patch("/me", response_model=schemas.UserOut)
def update_me(
    payload: schemas.UpdateProfileRequest,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()[:80]
    if payload.avatar is not None:
        user.avatar = payload.avatar
    if payload.bio is not None:
        user.bio = payload.bio.strip()
    if payload.native_language is not None:
        user.native_language = payload.native_language
    db.commit()
    db.refresh(user)
    return _public_user(user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    payload: schemas.DeleteAccountRequest,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanently delete the account and everything owned by it."""
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=403, detail="Password does not match")
    if user.is_demo:
        raise HTTPException(status_code=403, detail="The shared demo account cannot be deleted")

    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
