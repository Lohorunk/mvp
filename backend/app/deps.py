from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app import models as m
from app.db import get_db
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> m.User:
    user_id = decode_access_token(token)
    user = db.get(m.User, int(user_id)) if user_id and user_id.isdigit() else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Требуется вход в систему",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
