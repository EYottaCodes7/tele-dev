from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import ratelimit
from app.core.config import COOKIE_NAME, get_settings
from app.core.db import get_db
from app.core.deps import get_current_user, get_optional_user
from app.core.security import (
    create_access_token, hash_password, verify_password, verify_telegram_login,
)
from app.models import Profile, User
from app.schemas.user import ChangePasswordIn, LoginIn, MeOut, RegisterIn, TelegramLoginIn, TokenOut
from app.services import gamification as G
from app.services import profiles as P

router = APIRouter(prefix="/auth", tags=["auth"])

def start_session(response: Response, user_id: int) -> TokenOut:
    """Sign the user in: an httpOnly cookie for the web app (scripts can't read it) and the same
    token in the body for API clients."""
    s = get_settings()
    token = create_access_token(user_id)
    response.set_cookie(COOKIE_NAME, token, max_age=s.access_token_minutes * 60, httponly=True,
                        secure=s.secure_cookies, samesite="lax", path="/")
    return TokenOut(access_token=token)


# Same message for unknown user and wrong password: don't reveal which accounts exist.
BAD_CREDS = HTTPException(401, "Incorrect username/email or password")


def _create_user(db: Session, *, username: str, display_name: str, email: str | None = None,
                 password: str | None = None, telegram_id: int | None = None,
                 avatar_url: str | None = None) -> User:
    user = User(username=username, email=email.lower() if email else None, telegram_id=telegram_id,
                password_hash=hash_password(password) if password else None)
    user.profile = Profile(display_name=display_name or username, avatar_url=avatar_url)
    db.add(user)
    db.flush()
    G.grant_badge(db, user.id, "welcome")
    return user


@router.post("/register", response_model=TokenOut, status_code=201,
             dependencies=[Depends(ratelimit.limit("register", 10, 3600))])
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.username == body.username)):
        raise HTTPException(409, "That username is taken")
    if db.scalar(select(User.id).where(User.email == body.email.lower())):
        raise HTTPException(409, "An account with that email already exists")
    try:
        user = _create_user(db, username=body.username, email=body.email, password=body.password,
                            display_name=body.display_name or body.username)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username or email already in use")
    return start_session(response, user.id)


@router.post("/login", response_model=TokenOut, dependencies=[Depends(ratelimit.limit("login", 20, 300))])
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    ident = body.identifier.strip().lower()
    user = db.scalar(select(User).where(or_(User.username == ident, User.email == ident)))
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        raise BAD_CREDS
    return start_session(response, user.id)


@router.post("/telegram", response_model=TokenOut, dependencies=[Depends(ratelimit.limit("tglogin", 20, 300))])
def telegram_login(body: TelegramLoginIn, response: Response, db: Session = Depends(get_db)):
    """Sign in with the Telegram Login Widget. Requires TELEDEV_TELEGRAM_BOT_TOKEN."""
    token = get_settings().telegram_bot_token
    if not token:
        raise HTTPException(503, "Telegram sign-in is not configured")
    payload = body.model_dump()
    if not verify_telegram_login(payload, token):
        raise HTTPException(401, "Telegram sign-in could not be verified")
    user = db.scalar(select(User).where(User.telegram_id == body.id))
    if not user:
        base = re.sub(r"[^a-z0-9_]", "", (body.username or f"tg{body.id}").lower())[:24] or f"tg{body.id}"
        if len(base) < 3:
            base = f"tg_{base}"
        username, n = base, 1
        while db.scalar(select(User.id).where(User.username == username)):
            n += 1
            username = f"{base}{n}"[:32]
        name = " ".join(x for x in (body.first_name, body.last_name) if x) or username
        user = _create_user(db, username=username, display_name=name, telegram_id=body.id,
                            avatar_url=body.photo_url)
        db.commit()
    elif not user.is_active:
        raise BAD_CREDS
    return start_session(response, user.id)


@router.post("/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/")


@router.get("/session")
def session(user: User | None = Depends(get_optional_user)):
    """Who am I? Always 200, so signed-out visitors don't produce error noise in browsers or logs."""
    if not user:
        return {"user": None}
    return {"user": MeOut(id=user.id, username=user.username, email=user.email, role=user.role,
                          created_at=user.created_at, onboarded=user.profile.onboarded,
                          has_password=bool(user.password_hash))}


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user)):
    return MeOut(id=user.id, username=user.username, email=user.email, role=user.role,
                 created_at=user.created_at, onboarded=user.profile.onboarded,
                 has_password=bool(user.password_hash))


@router.post("/change-password", status_code=204)
def change_password(body: ChangePasswordIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    db.commit()


@router.delete("/me", status_code=204)
def delete_me(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Account deletion: anonymises the account and removes personal data."""
    P.delete_account(db, user)
    db.commit()
    response.delete_cookie(COOKIE_NAME, path="/")
