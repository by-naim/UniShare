"""Authentication helpers for the local university resource library."""
import hashlib
import hmac
import secrets
import time

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import AuthSession, User

ITERATIONS = 600_000
SESSION_SECONDS = 8 * 60 * 60
bearer = HTTPBearer(auto_error=False)


def password_hash(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt, expected = encoded.split("$")
        if algorithm != "pbkdf2_sha256" or int(rounds) != ITERATIONS:
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> AuthSession:
    invalid = HTTPException(401, "Please sign in.", headers={"WWW-Authenticate": "Bearer"})
    if not credentials or len(credentials.credentials) > 128:
        raise invalid
    result = db.scalar(select(AuthSession).where(
        AuthSession.token_hash == token_digest(credentials.credentials),
        AuthSession.expires_at > int(time.time()),
    ))
    if result is None or result.user is None:
        raise invalid
    return result


def current_user(session: AuthSession = Depends(current_session)) -> User:
    return session.user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Administrator access is required.")
    return user


def optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User | None:
    """Guests may contribute; a presented bearer token must be valid."""
    if credentials is None:
        if request.headers.get("Authorization") is not None:
            raise HTTPException(401, "Please sign in.")
        return None
    return current_session(credentials, db).user
