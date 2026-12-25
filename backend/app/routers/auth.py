import re
import secrets
import time
from collections import OrderedDict
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.auth import (SESSION_SECONDS, current_session, current_user,
                              password_hash, token_digest, verify_password)
from backend.app.database import get_db
from backend.app.models import AuthSession, User

router = APIRouter(prefix="/auth", tags=["Authentication"])
_attempts = OrderedDict()
_lock = Lock()
_dummy_hash = password_hash("not-a-real-user-password")


def rate_limit(request: Request, action: str) -> None:
    # Process-local protection for the intended single-worker classroom demo.
    key = (action, request.client.host if request.client else "unknown")
    now = time.monotonic()
    with _lock:
        recent = [t for t in _attempts.get(key, []) if t > now - 60]
        if len(recent) >= 10:
            raise HTTPException(429, "Too many attempts. Try again in one minute.")
        _attempts[key] = recent + [now]
        _attempts.move_to_end(key)
        while len(_attempts) > 2048:
            _attempts.popitem(last=False)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class Register(Credentials):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Name is required.")
        return value.strip()


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str


class LoginResponse(BaseModel):
    token: str
    user: UserRead


@router.post("/register", response_model=UserRead, status_code=201)
def register(data: Register, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "register")
    user = User(name=data.name, email=data.email, password_hash=password_hash(data.password), role="student")
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists.")
    db.refresh(user)
    return user


@router.post("/login", response_model=LoginResponse)
def login(data: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    rate_limit(request, "login")
    response.headers["Cache-Control"] = "no-store"
    user = db.scalar(select(User).where(User.email == data.email))
    if not verify_password(data.password, user.password_hash if user else _dummy_hash) or user is None:
        raise HTTPException(401, "Incorrect email or password.")
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    db.add(AuthSession(token_hash=token_digest(token), user_id=user.id, expires_at=now + SESSION_SECONDS))
    db.commit()
    return LoginResponse(token=token, user=UserRead.model_validate(user))


@router.get("/me", response_model=UserRead)
def me(response: Response, user: User = Depends(current_user)):
    response.headers["Cache-Control"] = "no-store"
    return user


@router.post("/logout")
def logout(session: AuthSession = Depends(current_session), db: Session = Depends(get_db)):
    db.delete(session)
    db.commit()
    return {"message": "Signed out."}
