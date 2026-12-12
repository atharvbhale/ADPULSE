from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.identity import Membership, User, UserSession


@dataclass(frozen=True)
class AuthContext:
    user_id: int
    email: str
    organization_id: int
    role: str
    session_id: int


PASSWORD_HASH_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


def password_hash_needs_upgrade(encoded: str) -> bool:
    """Return whether a verified legacy hash should be upgraded at next login."""
    try:
        algorithm, rounds_text, _salt_hex, _digest_hex = encoded.split("$")
        return algorithm != "pbkdf2_sha256" or int(rounds_text) < PASSWORD_HASH_ITERATIONS
    except (ValueError, TypeError):
        return True


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds_text, salt_hex, expected_hex = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        rounds = int(rounds_text)
        if rounds < 100_000 or rounds > 2_000_000:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), rounds
        ).hex()
        return hmac.compare_digest(actual, expected_hex)
    except (ValueError, TypeError):
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(48)


def csrf_token_for_session(session_token: str) -> str:
    """Derive a stable, session-bound CSRF token so browser tabs cannot invalidate one another."""
    return hmac.new(
        session_token.encode("utf-8"),
        b"adpulse-csrf-v1",
        hashlib.sha256,
    ).hexdigest()


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def token_from_request(request: Request) -> str | None:
    cookie_token = request.cookies.get(settings.session_cookie_name)
    if cookie_token:
        return cookie_token
    authorization = request.headers.get("Authorization", "")
    scheme, _, value = authorization.partition(" ")
    if scheme.casefold() == "bearer" and value.strip():
        return value.strip()
    return None


def get_current_context(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthContext:
    token = token_from_request(request)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")

    now = datetime.now(timezone.utc)
    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
    )
    if session is None:
        raise HTTPException(status_code=401, detail="Session is invalid or expired")

    # Cookie-authenticated mutations require a per-session CSRF token. Bearer
    # clients are not ambient-cookie authenticated and do not use this check.
    if request.cookies.get(settings.session_cookie_name) and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        supplied_csrf = request.headers.get("X-CSRF-Token", "")
        expected_csrf = csrf_token_for_session(token)
        if not supplied_csrf or not hmac.compare_digest(supplied_csrf, expected_csrf):
            # Accept an existing pre-upgrade token during the rollout window.
            legacy_match = bool(supplied_csrf) and hmac.compare_digest(
                hash_session_token(supplied_csrf), session.csrf_token_hash
            )
            if not legacy_match:
                raise HTTPException(status_code=403, detail="CSRF validation failed")

    user = db.get(User, session.user_id)
    membership = db.scalar(
        select(Membership).where(
            Membership.user_id == session.user_id,
            Membership.organization_id == session.organization_id,
        )
    )
    if user is None or not user.is_active or membership is None:
        raise HTTPException(status_code=401, detail="Account access is no longer active")

    return AuthContext(
        user_id=user.id,
        email=user.email,
        organization_id=membership.organization_id,
        role=membership.role,
        session_id=session.id,
    )


def require_writer(context: AuthContext) -> None:
    if context.role not in {"owner", "admin", "strategist"}:
        raise HTTPException(status_code=403, detail="Your role does not permit this operation")


def create_session(db: Session, user: User, organization_id: int) -> tuple[str, str]:
    token = new_session_token()
    csrf_token = csrf_token_for_session(token)
    session = UserSession(
        user_id=user.id,
        organization_id=organization_id,
        token_hash=hash_session_token(token),
        csrf_token_hash=hash_session_token(csrf_token),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours),
    )
    db.add(session)
    db.commit()
    return token, csrf_token


def set_session_cookie(response, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


def clear_session_cookie(response) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite=settings.session_cookie_samesite,
    )


def rotate_csrf_token(db: Session, session_id: int) -> str:
    session = db.get(UserSession, session_id)
    if session is None or session.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Session is invalid or expired")
    token = new_session_token()
    session.csrf_token_hash = hash_session_token(token)
    db.commit()
    return token
