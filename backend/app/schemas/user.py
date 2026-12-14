from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,32}$")
RESERVED_USERNAMES = {"admin", "me", "api", "feed", "board", "saved", "settings", "login", "register",
                      "notifications", "help", "support", "teledev", "tele_dev", "users", "u", "posts"}


def _http_url(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    if not re.match(r"^https?://[^\s]+$", v):
        raise ValueError("must be an http(s) URL")
    return v


class RegisterIn(BaseModel):
    email: EmailStr
    username: str
    password: str = Field(min_length=8, max_length=72)
    display_name: str | None = Field(default=None, max_length=80)

    @field_validator("username")
    @classmethod
    def _username(cls, v: str) -> str:
        v = v.strip().lower()
        if not USERNAME_RE.match(v):
            raise ValueError("3-32 characters: lowercase letters, digits, underscore")
        if v in RESERVED_USERNAMES:
            raise ValueError("that username is reserved")
        return v

    @field_validator("password")
    @classmethod
    def _pw_bytes(cls, v: str) -> str:
        if len(v.encode()) > 72:
            raise ValueError("password too long (72 bytes max)")
        return v


class LoginIn(BaseModel):
    identifier: str  # email or username
    password: str


class TelegramLoginIn(BaseModel):
    id: int
    auth_date: int
    hash: str
    first_name: str | None = None
    last_name: str | None = None
    username: str | None = None
    photo_url: str | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    headline: str | None = Field(default=None, max_length=120)
    bio: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=80)
    avatar_url: str | None = None
    banner_url: str | None = None
    years_experience: int | None = Field(default=None, ge=0, le=60)
    currently_learning: str | None = Field(default=None, max_length=200)
    currently_building: str | None = Field(default=None, max_length=200)
    seeking: str | None = Field(default=None, max_length=200)
    open_to_help: bool | None = None
    visibility: Literal["public", "members", "private"] | None = None
    show_right_now: bool | None = None
    show_experience: bool | None = None
    show_activity: bool | None = None
    allow_contact: bool | None = None
    resume_public: bool | None = None
    onboarded: bool | None = None

    _urls = field_validator("avatar_url", "banner_url")(lambda cls, v: _http_url(v))


class SkillsIn(BaseModel):
    skills: list[str] = Field(default_factory=list, max_length=30)
    interests: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("skills", "interests")
    @classmethod
    def _clean(cls, v: list[str]) -> list[str]:
        out, seen = [], set()
        for s in v:
            s = re.sub(r"\s+", " ", s.strip())
            if not s or len(s) > 48:
                raise ValueError("each entry must be 1-48 characters")
            if s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
        return out


class LinkIn(BaseModel):
    kind: Literal["github", "linkedin", "x", "telegram", "website", "resume", "other"]
    url: str

    _u = field_validator("url")(lambda cls, v: _http_url(v) or (_ for _ in ()).throw(ValueError("url required")))


class ProjectIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    url: str | None = None
    repo_url: str | None = None

    _urls = field_validator("url", "repo_url")(lambda cls, v: _http_url(v))


class ExperienceIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    company: str | None = Field(default=None, max_length=120)
    start_year: int | None = Field(default=None, ge=1970, le=2100)
    end_year: int | None = Field(default=None, ge=1970, le=2100)
    description: str | None = Field(default=None, max_length=1000)


class MeOut(BaseModel):
    id: int
    username: str
    email: str | None
    role: str
    created_at: datetime
    onboarded: bool
    has_password: bool
