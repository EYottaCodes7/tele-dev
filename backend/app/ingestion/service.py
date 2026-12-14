"""Normalise, deduplicate, and persist messages from any adapter."""
from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.base import RawMessage, RetryableSourceError, SourceAdapter, SourceUnavailable
from app.ingestion.categorize import categorize
from app.models import ImportedItem, Source
from app.models.base import utcnow

log = logging.getLogger("teledev.ingestion")

REFRESH_WINDOW = timedelta(days=7)  # how far back we re-check for edits/deletions
REFRESH_MAX = 200


@dataclass
class SyncResult:
    source: str
    fetched: int = 0
    created: int = 0
    updated: int = 0
    duplicates: int = 0
    deleted: int = 0
    skipped: int = 0
    error: str | None = None
    retry_after: int | None = None
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def content_hash(text: str) -> str:
    norm = re.sub(r"\s+", " ", text).strip().casefold()
    return hashlib.sha256(norm.encode()).hexdigest()


def make_title(text: str) -> str:
    lines = [ln.strip(" \t*_#>•-—") for ln in text.splitlines() if ln.strip()]
    title = lines[0] if lines else text.strip()
    if len(title) < 15 and len(lines) > 1:
        title = f"{title} — {lines[1]}"
    if len(title) > 120:
        title = title[:117].rsplit(" ", 1)[0] + "…"
    return title


def upsert_message(db: Session, source: Source, raw: RawMessage, result: SyncResult) -> None:
    text = (raw.text or "").strip()
    if not text:
        result.skipped += 1  # media-only posts have nothing we can show or search
        return
    h = content_hash(text)
    existing = db.scalar(select(ImportedItem).where(
        ImportedItem.source_id == source.id, ImportedItem.external_id == raw.external_id))
    if existing:
        if existing.content_hash != h:  # edited upstream
            existing.text, existing.content_hash, existing.title = text, h, make_title(text)
            existing.edited_at = raw.edited_at or utcnow()
            if existing.category_source != "manual":
                existing.category, _ = categorize(text, source.default_category)
            result.updated += 1
        if existing.status == "unavailable":
            existing.status = "active"
        return
    cat, _ = categorize(text, source.default_category)
    dup = db.scalar(select(ImportedItem.id).where(
        ImportedItem.content_hash == h, ImportedItem.duplicate_of_id.is_(None),
        ImportedItem.status == "active").order_by(ImportedItem.published_at))
    db.add(ImportedItem(
        source_id=source.id, external_id=raw.external_id, title=make_title(text), text=text,
        original_url=raw.url, published_at=raw.published_at, edited_at=raw.edited_at,
        category=cat, has_media=raw.has_media, status="active", content_hash=h, duplicate_of_id=dup,
    ))
    db.flush()
    if dup:
        result.duplicates += 1
    result.created += 1


def ingest_messages(db: Session, source: Source, messages: list[RawMessage], result: SyncResult) -> None:
    result.fetched += len(messages)
    for raw in sorted(messages, key=lambda m: m.external_id):
        upsert_message(db, source, raw, result)


def refresh_recent(db: Session, source: Source, adapter: SourceAdapter, result: SyncResult) -> None:
    cutoff = utcnow() - REFRESH_WINDOW
    items = db.scalars(select(ImportedItem).where(
        ImportedItem.source_id == source.id, ImportedItem.published_at >= cutoff,
        ImportedItem.status.in_(("active", "unavailable"))
    ).order_by(ImportedItem.published_at.desc()).limit(REFRESH_MAX)).all()
    if not items:
        return
    current = adapter.refresh(source.handle, [i.external_id for i in items])
    for it in items:
        if it.external_id not in current:
            continue  # adapter could not verify: leave untouched
        raw = current[it.external_id]
        if raw is None:
            it.status = "deleted"  # deleted upstream: hide from feed, keep the row for audit
            result.deleted += 1
        else:
            upsert_message(db, source, raw, result)


def sync_source(db: Session, source: Source, adapter: SourceAdapter, *, limit: int = 200) -> SyncResult:
    """Pull new messages for one source, then re-check recent ones. Never raises for expected
    source problems; they are recorded on the source and in the result."""
    result = SyncResult(source=source.handle)
    try:
        since_id = db.scalar(select(ImportedItem.external_id).where(
            ImportedItem.source_id == source.id).order_by(ImportedItem.external_id.desc()).limit(1))
        ingest_messages(db, source, adapter.fetch(source.handle, since_id=since_id, limit=limit), result)
        refresh_recent(db, source, adapter, result)
        source.last_synced_at, source.last_error = utcnow(), None
    except SourceUnavailable as e:
        result.error = str(e)
        source.last_error = f"unavailable: {e}"
        log.warning("source %s unavailable: %s", source.handle, e)
    except RetryableSourceError as e:
        result.error, result.retry_after = str(e), e.retry_after
        source.last_error = f"retry in {e.retry_after}s: {e}"
        log.warning("source %s rate limited: %s", source.handle, e)
    db.commit()
    return result
