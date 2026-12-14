from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import constants as C
from app.core.db import get_db
from app.core.deps import require_admin
from app.ingestion.runner import sync_one
from app.models import Comment, ImportedItem, Post, Report, Source, User

router = APIRouter(prefix="/admin", tags=["admin"])


class SourceIn(BaseModel):
    handle: str = Field(pattern=r"^@?[A-Za-z0-9_]{4,64}$")
    title: str = Field(min_length=1, max_length=200)
    access_mode: Literal["mtproto", "bot", "fixture"] = "mtproto"
    default_category: str | None = None


class SourcePatch(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    enabled: bool | None = None
    default_category: str | None = None


def _src(s: Source, db: Session) -> dict:
    n = db.scalar(select(func.count(ImportedItem.id)).where(ImportedItem.source_id == s.id))
    return {"id": s.id, "handle": s.handle, "title": s.title, "kind": s.kind, "access_mode": s.access_mode,
            "enabled": s.enabled, "default_category": s.default_category, "last_synced_at": s.last_synced_at,
            "last_error": s.last_error, "items": n}


@router.get("/sources")
def list_sources(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [_src(s, db) for s in db.scalars(select(Source).order_by(Source.id))]


@router.post("/sources", status_code=201)
def add_source(body: SourceIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if body.default_category and body.default_category not in C.CATEGORIES:
        raise HTTPException(422, "Unknown category")
    s = Source(kind="telegram", handle=body.handle.lstrip("@"), title=body.title, access_mode=body.access_mode,
               default_category=body.default_category)
    db.add(s)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Source already exists")
    return _src(s, db)


@router.patch("/sources/{sid}")
def patch_source(sid: int, body: SourcePatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    s = db.get(Source, sid)
    if not s:
        raise HTTPException(404, "Source not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(s, k, v)
    db.commit()
    return _src(s, db)


@router.post("/sources/{sid}/sync")
def sync_source_now(sid: int, limit: int = 200, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    s = db.get(Source, sid)
    if not s:
        raise HTTPException(404, "Source not found")
    return sync_one(db, s, limit=min(limit, 500)).as_dict()


@router.patch("/items/{item_id}")
def recategorize(item_id: int, category: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Manual override; the ingestion rules will no longer touch this item's category."""
    if category not in C.CATEGORIES:
        raise HTTPException(422, "Unknown category")
    it = db.get(ImportedItem, item_id)
    if not it:
        raise HTTPException(404, "Item not found")
    it.category, it.category_source = category, "manual"
    db.commit()
    return {"id": it.id, "category": it.category}


@router.get("/stats")
def stats(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Launch-day dashboard numbers."""
    def n(model, *where):
        return db.scalar(select(func.count(model.id)).where(*where)) or 0
    broken = db.scalars(select(Source).where(Source.enabled.is_(True), Source.last_error.is_not(None))).all()
    return {
        "users": n(User, User.is_active.is_(True)), "posts": n(Post, Post.status.in_(("open", "closed"))),
        "comments": n(Comment, Comment.status == "visible"),
        "feed_items": n(ImportedItem, ImportedItem.status == "active", ImportedItem.duplicate_of_id.is_(None)),
        "open_reports": n(Report, Report.status == "open"),
        "sources_with_errors": [{"id": s.id, "handle": s.handle, "error": s.last_error} for s in broken],
    }
