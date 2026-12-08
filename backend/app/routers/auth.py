from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=schemas.AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.RegisterRequest, db: Session = Depends(get_db)):
    existing = db.execute(
        select(models.User).where(
            or_(models.User.email == payload.email.lower(), models.User.username == payload.username)
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="Email or username already in use")

    display_name = payload.display_name or payload.username
    user = models.User(
        email=payload.email.lower(),
        username=payload.username,
        password_hash=hash_password(payload.password),
        display_name=display_name,
        avatar=payload.avatar or "🙂",
        native_language=payload.native_language or "en",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Every new learner is auto-enrolled in the flagship Japanese course family.
    ja = db.execute(select(models.Language).where(models.Language.code == "ja")).scalar_one_or_none()
    if ja:
        db.add(models.Enrollment(user_id=user.id, language_id=ja.id, current_level="A1", target_level="B1"))
        db.commit()

    token = create_access_token(user.id)
    return schemas.AuthResponse(token=token, user=schemas.UserOut.model_validate(user))


@router.post("/login", response_model=schemas.AuthResponse)
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    ident = payload.identifier.strip().lower()
    user = db.execute(
        select(models.User).where(or_(models.User.email == ident, models.User.username == payload.identifier.strip()))
    ).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(user.id)
    return schemas.AuthResponse(token=token, user=schemas.UserOut.model_validate(user))


@router.get("/me", response_model=schemas.UserOut)
def me(user: models.User = Depends(get_current_user)):
    return schemas.UserOut.model_validate(user)


@router.patch("/me", response_model=schemas.UserOut)
def update_me(
    payload: schemas.UpdateProfileRequest,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.avatar is not None:
        user.avatar = payload.avatar
    if payload.bio is not None:
        user.bio = payload.bio
    if payload.native_language is not None:
        user.native_language = payload.native_language
    db.commit()
    db.refresh(user)
    return schemas.UserOut.model_validate(user)
