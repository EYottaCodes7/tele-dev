from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import constants as C
from app.core.db import get_db
from app.core.deps import get_optional_user
from app.models import Bookmark, ImportedItem, Source, User

router = APIRouter(tags=["discovery"])


def make_excerpt(title: str, text: str, limit: int = 320) -> str:
    """The title is derived from the text's first line; don't show that line twice on a card.
    The stored text itself is never altered, only this display excerpt."""
    first, _, rest = text.partition("\n")
    if rest.strip() and first.strip(" \t*_#>•-—") == title:
        text = rest.strip()
    return text[:limit] + ("…" if len(text) > limit else "")


def serialize_item(item: ImportedItem, viewer_bookmarks: set[int], *, full: bool = False) -> dict:
    src = item.source
    return {
        "id": item.id,
        "title": item.title,
        "excerpt": make_excerpt(item.title, item.text),
        "text": item.text if full else None,
        "category": item.category,
        "category_label": C.CATEGORIES.get(item.category, item.category),
        "has_media": item.has_media,
        "published_at": item.published_at,
        "edited_at": item.edited_at,
        "original_url": item.original_url,  # always present when Telegram gave us one
        "source": {"id": src.id, "title": src.title, "handle": src.handle, "kind": src.kind,
                   "url": f"https://t.me/{src.handle}" if src.kind == "telegram" else None},
        "bookmarked": item.id in viewer_bookmarks,
    }


def _bookmarked_ids(db: Session, viewer: User | None) -> set[int]:
    if not viewer:
        return set()
    return set(db.scalars(select(Bookmark.target_id).where(
        Bookmark.user_id == viewer.id, Bookmark.target_type == "item")))


@router.get("/meta")
def meta(db: Session = Depends(get_db)):
    """Static vocab for building filters and forms."""
    counts = dict(db.execute(select(ImportedItem.category, func.count(ImportedItem.id)).where(
        ImportedItem.status == "active", ImportedItem.duplicate_of_id.is_(None)).group_by(ImportedItem.category)).all())
    return {
        "categories": [{"key": k, "label": v, "count": counts.get(k, 0)} for k, v in C.CATEGORIES.items()],
        "post_types": [{"key": k, "label": v, "on_board": k in C.BOARD_TYPES} for k, v in C.POST_TYPES.items()],
        "link_kinds": list(C.LINK_KINDS),
        "visibility": list(C.VISIBILITY),
        "report_reasons": list(C.REPORT_REASONS),
    }


@router.get("/feed")
def feed(
    category: str | None = None, q: str | None = None, source_id: int | None = None,
    page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=50),
    viewer: User | None = Depends(get_optional_user), db: Session = Depends(get_db),
):
    """Newest-first feed of attributed, imported content. Deliberately no ranking algorithm yet."""
    if category and category not in C.CATEGORIES:
        raise HTTPException(422, "Unknown category")
    stmt = select(ImportedItem).join(Source, Source.id == ImportedItem.source_id).where(
        ImportedItem.status == "active", ImportedItem.duplicate_of_id.is_(None), Source.enabled.is_(True))
    if category:
        stmt = stmt.where(ImportedItem.category == category)
    if source_id:
        stmt = stmt.where(ImportedItem.source_id == source_id)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(ImportedItem.title).like(like), func.lower(ImportedItem.text).like(like)))
    rows = db.scalars(stmt.order_by(ImportedItem.published_at.desc(), ImportedItem.id.desc())
                      .offset((page - 1) * limit).limit(limit + 1)).all()
    bm = _bookmarked_ids(db, viewer)
    return {"items": [serialize_item(i, bm) for i in rows[:limit]],
            "next_page": page + 1 if len(rows) > limit else None}


@router.get("/feed/{item_id}")
def item_detail(item_id: int, viewer: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    item = db.get(ImportedItem, item_id)
    if not item or item.status != "active":
        raise HTTPException(404, "Item not found or no longer available at the source")
    return serialize_item(item, _bookmarked_ids(db, viewer), full=True)


@router.get("/sources")
def public_sources(db: Session = Depends(get_db)):
    rows = db.scalars(select(Source).where(Source.enabled.is_(True)).order_by(Source.title)).all()
    return [{"id": s.id, "title": s.title, "handle": s.handle, "kind": s.kind,
             "url": f"https://t.me/{s.handle}" if s.kind == "telegram" else None} for s in rows]
