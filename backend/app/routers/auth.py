from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app import schemas as s
from app.db import get_db
from app.deps import get_current_user
from app.security import create_access_token, verify_password
from app.serializers import user_out

router = APIRouter(prefix="/api/auth", tags=["Аутентификация"])


def _authenticate(db: Session, username: str, password: str) -> m.User:
    user = db.scalar(select(m.User).where(m.User.username == username))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Неверный логин или пароль")
    return user


@router.post("/login", response_model=s.TokenResponse, summary="Вход по логину и паролю (JSON)")
def login(body: s.LoginRequest, db: Session = Depends(get_db)) -> s.TokenResponse:
    user = _authenticate(db, body.username, body.password)
    return s.TokenResponse(access_token=create_access_token(str(user.id)))


@router.post("/token", response_model=s.TokenResponse, include_in_schema=True,
             summary="Вход через форму OAuth2 (для кнопки Authorize в /docs)")
def token(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> s.TokenResponse:
    user = _authenticate(db, form.username, form.password)
    return s.TokenResponse(access_token=create_access_token(str(user.id)))


@router.get("/me", response_model=s.UserOut, summary="Текущий пользователь")
def me(user: m.User = Depends(get_current_user)) -> s.UserOut:
    return user_out(user)
