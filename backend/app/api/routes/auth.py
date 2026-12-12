import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import (
    AuthContext,
    clear_session_cookie,
    create_session,
    get_current_context,
    hash_password,
    password_hash_needs_upgrade,
    set_session_cookie,
    verify_password,
    csrf_token_for_session,
    token_from_request,
)
from app.core.database import get_db
from app.core.login_throttle import retry_after, record_failure, clear_failures
from app.models.identity import Membership, Organization, User, UserSession
from app.models.workspace import Workspace

router = APIRouter(prefix="/auth", tags=["authentication"])
_DUMMY_PASSWORD_HASH = hash_password("not-a-real-user-password-for-timing")


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=12, max_length=256)
    organization_name: str = Field(min_length=2, max_length=160)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=1, max_length=256)


def normalize_email(value: str) -> str:
    email = value.strip().casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    return email


def public_user(user: User, organization: Organization, role: str) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "organization": {"id": organization.id, "name": organization.name},
        "role": role,
        "email_verified": user.email_verified_at is not None,
    }


def register_session_response(db: Session, user: User, org: Organization, role: str, response: Response):
    token, csrf_token = create_session(db, user, org.id)
    set_session_cookie(response, token)
    response.headers["X-CSRF-Token"] = csrf_token
    return public_user(user, org, role)


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    email = normalize_email(payload.email)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    organization = Organization(name=payload.organization_name.strip())
    if not organization.name:
        raise HTTPException(status_code=422, detail="Organization name cannot be blank")
    user = User(email=email, password_hash=hash_password(payload.password))
    db.add_all([organization, user])
    db.flush()
    membership = Membership(user_id=user.id, organization_id=organization.id, role="owner")
    workspace = Workspace(
        organization_id=organization.id,
        name="Default workspace",
        description="Your organisation's starting workspace",
        is_default=True,
    )
    db.add_all([membership, workspace])
    db.commit()
    db.refresh(user)
    db.refresh(organization)
    return register_session_response(db, user, organization, "owner", response)


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    email = normalize_email(payload.email)
    ip_address = request.client.host if request.client else "unknown"
    wait_seconds = retry_after(ip_address, email)
    if wait_seconds is not None:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Try again after the cooldown.",
            headers={"Retry-After": str(wait_seconds)},
        )

    user = db.scalar(select(User).where(User.email == email))
    # Verify against a dummy hash for unknown accounts to reduce timing differences.
    encoded_hash = user.password_hash if user is not None else _DUMMY_PASSWORD_HASH
    password_valid = verify_password(payload.password, encoded_hash)
    if user is None or not password_valid:
        record_failure(ip_address, email)
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Email or password is incorrect")

    # Upgrade verified legacy PBKDF2 hashes without forcing a password reset.
    if password_hash_needs_upgrade(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.commit()

    clear_failures(ip_address, email)
    membership = db.scalar(
        select(Membership).where(Membership.user_id == user.id).order_by(Membership.created_at.asc())
    )
    if membership is None:
        raise HTTPException(status_code=403, detail="This account has no organisation membership")
    organization = db.get(Organization, membership.organization_id)
    if organization is None:
        raise HTTPException(status_code=403, detail="Organisation is unavailable")
    return register_session_response(db, user, organization, membership.role, response)


@router.post("/logout", status_code=204)
def logout(
    response: Response,
    context: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    session = db.get(UserSession, context.session_id)
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()
    clear_session_cookie(response)
    response.status_code = 204
    return response


@router.get("/me")
def me(context: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    user = db.get(User, context.user_id)
    organization = db.get(Organization, context.organization_id)
    if user is None or organization is None:
        raise HTTPException(status_code=401, detail="Account context is unavailable")
    return public_user(user, organization, context.role)


@router.get("/csrf")
def csrf_token(
    request: Request,
    response: Response,
    context: AuthContext = Depends(get_current_context),
):
    session_token = token_from_request(request)
    if not session_token:
        raise HTTPException(status_code=401, detail="Authentication required")
    token = csrf_token_for_session(session_token)
    response.headers["X-CSRF-Token"] = token
    return {"status": "ok"}
