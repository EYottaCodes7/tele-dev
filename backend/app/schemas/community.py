from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

PostType = Literal["discussion", "question", "collab_build", "collab_study", "offer_help"]


class PostIn(BaseModel):
    type: PostType
    title: str = Field(min_length=5, max_length=160)
    body: str = Field(min_length=10, max_length=8000)
    tags: list[str] = Field(default_factory=list, max_length=6)
    timezone_hint: str | None = Field(default=None, max_length=40)

    @field_validator("title", "body")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class PostUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=160)
    body: str | None = Field(default=None, min_length=10, max_length=8000)
    tags: list[str] | None = Field(default=None, max_length=6)
    timezone_hint: str | None = Field(default=None, max_length=40)


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    parent_id: int | None = None

    @field_validator("body")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("comment cannot be empty")
        return v


class ReportIn(BaseModel):
    target_type: Literal["post", "comment", "user", "item"]
    target_id: int
    reason: Literal["spam", "abuse", "scam", "off_topic", "privacy", "other"]
    details: str | None = Field(default=None, max_length=1000)


class FeedbackIn(BaseModel):
    message: str = Field(min_length=3, max_length=3000)
    contact: str | None = Field(default=None, max_length=200)


class BookmarkIn(BaseModel):
    target_type: Literal["item", "post"]
    target_id: int
