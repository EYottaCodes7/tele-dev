"""Externally sourced content. Kept separate from user posts on purpose: different owner,
different update lifecycle (edits/deletes upstream), different attribution rules."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UTCDateTime, utcnow


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (UniqueConstraint("kind", "handle"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), default="telegram")  # telegram | rss (later)
    handle: Mapped[str] = mapped_column(String(100))  # channel username without @
    title: Mapped[str] = mapped_column(String(200))
    access_mode: Mapped[str] = mapped_column(String(16), default="mtproto")  # mtproto | bot | fixture
    default_category: Mapped[str | None] = mapped_column(String(24))  # used when rules find nothing
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_error: Mapped[str | None] = mapped_column(Text)
    bot_update_offset: Mapped[int | None] = mapped_column(Integer)  # Bot API getUpdates cursor
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ImportedItem(Base):
    __tablename__ = "imported_items"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id"),  # idempotent ingestion
        Index("ix_items_feed", "status", "published_at"),
        Index("ix_items_category", "category", "published_at"),
        Index("ix_items_hash", "content_hash"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    external_id: Mapped[int] = mapped_column(Integer)  # Telegram message id
    title: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)  # original text, preserved verbatim
    original_url: Mapped[str | None] = mapped_column(String(500))
    published_at: Mapped[datetime] = mapped_column(UTCDateTime)
    edited_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    category: Mapped[str] = mapped_column(String(24), default="other")
    category_source: Mapped[str] = mapped_column(String(10), default="rule")  # rule | manual
    has_media: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active | deleted | unavailable | hidden
    content_hash: Mapped[str] = mapped_column(String(64))
    duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("imported_items.id", ondelete="SET NULL"))
    first_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    source: Mapped[Source] = relationship()


class Bookmark(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "target_type", "target_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    target_type: Mapped[str] = mapped_column(String(8))  # item | post
    target_id: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
