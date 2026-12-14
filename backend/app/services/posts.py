from __future__ import annotations

import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Block, Bookmark, Comment, Post, PostTag, ProfileLink, Reaction, Tag, User,
)
from app.services import profiles as P


def normalize_tags(raw: list[str]) -> list[str]:
    out: list[str] = []
    for t in raw:
        t = re.sub(r"[^a-z0-9+#.\-]+", "-", t.strip().lower().lstrip("#")).strip("-")[:32]
        if t and t not in out:
            out.append(t)
    return out[:6]


def set_post_tags(db: Session, post: Post, tags: list[str]) -> None:
    post.tags.clear()
    db.flush()
    for slug in normalize_tags(tags):
        tag = db.scalar(select(Tag).where(Tag.slug == slug))
        if not tag:
            tag = Tag(slug=slug)
            db.add(tag)
            db.flush()
        post.tags.append(PostTag(tag_id=tag.id))
    db.flush()


def hidden_author_ids(db: Session, viewer: User | None) -> set[int]:
    """People whose content the viewer should not see (blocked either way)."""
    if not viewer:
        return set()
    rows = db.execute(select(Block.blocker_id, Block.blocked_id).where(
        (Block.blocker_id == viewer.id) | (Block.blocked_id == viewer.id))).all()
    return {b if a == viewer.id else a for a, b in rows}


def upvote_count(db: Session, target_type: str, target_id: int) -> int:
    return db.scalar(select(func.count(Reaction.id)).where(
        Reaction.target_type == target_type, Reaction.target_id == target_id))


def viewer_upvoted(db: Session, viewer: User | None, target_type: str, target_id: int) -> bool:
    if not viewer:
        return False
    return bool(db.scalar(select(Reaction.id).where(
        Reaction.user_id == viewer.id, Reaction.target_type == target_type, Reaction.target_id == target_id)))


def telegram_contact(db: Session, post: Post, viewer: User | None) -> str | None:
    """Simple contact action: the author's Telegram link, only for signed-in members and only
    if the author opted in (profile.allow_contact) and their profile is visible to members."""
    if not viewer or viewer.id == post.author_id:
        return None
    author = post.author
    p = author.profile
    if not p.allow_contact or p.visibility == "private":
        return None
    link = db.scalar(select(ProfileLink).where(ProfileLink.user_id == author.id, ProfileLink.kind == "telegram"))
    return link.url if link else None


def serialize_post(db: Session, post: Post, viewer: User | None, *, full: bool = False) -> dict:
    comment_count = db.scalar(select(func.count(Comment.id)).where(
        Comment.post_id == post.id, Comment.status == "visible"))
    out = {
        "id": post.id,
        "type": post.type,
        "title": post.title,
        "body": post.body if full else (post.body[:280] + ("…" if len(post.body) > 280 else "")),
        "tags": [pt.tag.slug for pt in post.tags],
        "status": post.status,
        "timezone_hint": post.timezone_hint,
        "created_at": post.created_at,
        "updated_at": post.updated_at,
        "closed_at": post.closed_at,
        "author": P.card(db, post.author),
        "upvotes": upvote_count(db, "post", post.id),
        "comments": comment_count,
        "viewer": {
            "upvoted": viewer_upvoted(db, viewer, "post", post.id),
            "bookmarked": bool(viewer and db.scalar(select(Bookmark.id).where(
                Bookmark.user_id == viewer.id, Bookmark.target_type == "post", Bookmark.target_id == post.id))),
            "is_author": bool(viewer and viewer.id == post.author_id),
        },
    }
    if full:
        out["contact_telegram"] = telegram_contact(db, post, viewer)
    return out


def serialize_comment(db: Session, c: Comment, viewer: User | None) -> dict:
    return {
        "id": c.id, "post_id": c.post_id, "parent_id": c.parent_id,
        "body": c.body if c.status == "visible" else "[removed]",
        "status": c.status,
        "created_at": c.created_at,
        "author": P.card(db, c.author),
        "upvotes": upvote_count(db, "comment", c.id),
        "viewer": {"upvoted": viewer_upvoted(db, viewer, "comment", c.id),
                   "is_author": bool(viewer and viewer.id == c.author_id)},
    }
