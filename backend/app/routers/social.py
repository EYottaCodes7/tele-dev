from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import ratelimit
from app.core.db import get_db
from app.core.deps import get_current_user, get_optional_user
from app.models import Block, Bookmark, Follow, ImportedItem, Notification, Post, User
from app.schemas.community import BookmarkIn
from app.services import posts as S
from app.services import profiles as P
from app.services.notifications import notify
from app.routers.feed import serialize_item

router = APIRouter(tags=["social"])


# ---- follow / block -----------------------------------------------------------------
@router.post("/users/{username}/follow", dependencies=[Depends(ratelimit.limit("follow", 60, 3600))])
def follow(username: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    target = P.user_by_username(db, username)
    if target.id == user.id:
        raise HTTPException(400, "You can't follow yourself")
    if P.is_blocked_either_way(db, user.id, target.id):
        raise HTTPException(403, "You can't follow this user")
    if not P.visible_to(target.profile, "member"):
        raise HTTPException(404, "User not found")
    if not db.scalar(select(Follow.id).where(Follow.follower_id == user.id, Follow.followee_id == target.id)):
        db.add(Follow(follower_id=user.id, followee_id=target.id))
        db.flush()
        notify(db, user_id=target.id, kind="follow", actor_id=user.id, ref_type="user", ref_id=user.id)
    db.commit()
    return {"following": True, **P.counts(db, target.id)}


@router.delete("/users/{username}/follow")
def unfollow(username: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    target = P.user_by_username(db, username)
    db.execute(delete(Follow).where(Follow.follower_id == user.id, Follow.followee_id == target.id))
    db.commit()
    return {"following": False, **P.counts(db, target.id)}


def _people(db: Session, viewer: User | None, ids: list[int]) -> list[dict]:
    hidden = S.hidden_author_ids(db, viewer)
    out = []
    for u in db.scalars(select(User).where(User.id.in_(ids), User.is_active.is_(True))):
        if u.id in hidden:
            continue
        if not P.visible_to(u.profile, P.audience_for(viewer, u)):
            continue
        out.append(P.card(db, u))
    return out


@router.get("/users/{username}/followers")
def followers(username: str, page: int = Query(1, ge=1), viewer: User | None = Depends(get_optional_user),
              db: Session = Depends(get_db)):
    t = P.user_by_username(db, username)
    ids = list(db.scalars(select(Follow.follower_id).where(Follow.followee_id == t.id)
                          .order_by(Follow.created_at.desc()).offset((page - 1) * 50).limit(50)))
    return {"users": _people(db, viewer, ids)}


@router.get("/users/{username}/following")
def following(username: str, page: int = Query(1, ge=1), viewer: User | None = Depends(get_optional_user),
              db: Session = Depends(get_db)):
    t = P.user_by_username(db, username)
    ids = list(db.scalars(select(Follow.followee_id).where(Follow.follower_id == t.id)
                          .order_by(Follow.created_at.desc()).offset((page - 1) * 50).limit(50)))
    return {"users": _people(db, viewer, ids)}


@router.post("/users/{username}/block")
def block(username: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    target = P.user_by_username(db, username)
    if target.id == user.id:
        raise HTTPException(400, "You can't block yourself")
    if not db.scalar(select(Block.id).where(Block.blocker_id == user.id, Block.blocked_id == target.id)):
        db.add(Block(blocker_id=user.id, blocked_id=target.id))
    # blocking severs follows in both directions
    db.execute(delete(Follow).where(
        ((Follow.follower_id == user.id) & (Follow.followee_id == target.id))
        | ((Follow.follower_id == target.id) & (Follow.followee_id == user.id))))
    db.commit()
    return {"blocked": True}


@router.delete("/users/{username}/block")
def unblock(username: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    target = P.user_by_username(db, username)
    db.execute(delete(Block).where(Block.blocker_id == user.id, Block.blocked_id == target.id))
    db.commit()
    return {"blocked": False}


# ---- bookmarks ------------------------------------------------------------------------------
@router.post("/bookmarks", status_code=201)
def add_bookmark(body: BookmarkIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    model = ImportedItem if body.target_type == "item" else Post
    target = db.get(model, body.target_id)
    if not target or getattr(target, "status", "active") in ("removed", "deleted", "hidden"):
        raise HTTPException(404, "Nothing to save")
    if not db.scalar(select(Bookmark.id).where(Bookmark.user_id == user.id, Bookmark.target_type == body.target_type,
                                               Bookmark.target_id == body.target_id)):
        db.add(Bookmark(user_id=user.id, target_type=body.target_type, target_id=body.target_id))
        db.commit()
    return {"saved": True}


@router.delete("/bookmarks/{target_type}/{target_id}")
def remove_bookmark(target_type: str, target_id: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    db.execute(delete(Bookmark).where(Bookmark.user_id == user.id, Bookmark.target_type == target_type,
                                      Bookmark.target_id == target_id))
    db.commit()
    return {"saved": False}


@router.get("/bookmarks")
def my_bookmarks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The 'Saved / read later' list. Items that were deleted upstream are listed as unavailable
    rather than silently vanishing."""
    rows = db.scalars(select(Bookmark).where(Bookmark.user_id == user.id).order_by(Bookmark.created_at.desc())).all()
    out = []
    for b in rows:
        if b.target_type == "item":
            it = db.get(ImportedItem, b.target_id)
            if not it:
                continue
            if it.status != "active":
                out.append({"type": "item", "saved_at": b.created_at,
                            "item": {"id": it.id, "unavailable": True, "title": it.title,
                                     "original_url": it.original_url}})
            else:
                out.append({"type": "item", "saved_at": b.created_at, "item": serialize_item(it, {it.id})})
        else:
            p = db.get(Post, b.target_id)
            if p and p.status in ("open", "closed"):
                out.append({"type": "post", "saved_at": b.created_at, "post": S.serialize_post(db, p, user)})
    return {"bookmarks": out}


# ---- notifications ------------------------------------------------------------------------------
@router.get("/notifications")
def notifications(unread_only: bool = False, page: int = Query(1, ge=1), user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    rows = db.scalars(stmt.order_by(Notification.created_at.desc(), Notification.id.desc())
                      .offset((page - 1) * 30).limit(31)).all()
    out = []
    for n in rows[:30]:
        actor = db.get(User, n.actor_id) if n.actor_id else None
        post = db.get(Post, n.post_id) if n.post_id else None
        out.append({
            "id": n.id, "kind": n.kind, "created_at": n.created_at, "read": n.read_at is not None,
            "actor": P.card(db, actor) if actor else None,
            "post": {"id": post.id, "title": post.title} if post and post.status in ("open", "closed") else None,
        })
    return {"notifications": out, "next_page": page + 1 if len(rows) > 30 else None}


@router.get("/notifications/unread-count")
def unread_count(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from sqlalchemy import func
    return {"count": db.scalar(select(func.count(Notification.id)).where(
        Notification.user_id == user.id, Notification.read_at.is_(None)))}


@router.post("/notifications/read", status_code=204)
def mark_read(ids: list[int] | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from datetime import datetime, timezone
    stmt = select(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    if ids:
        stmt = stmt.where(Notification.id.in_(ids))
    now = datetime.now(timezone.utc)
    for n in db.scalars(stmt):
        n.read_at = now
    db.commit()
