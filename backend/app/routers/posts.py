from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import constants as C
from app.core import ratelimit
from app.core.db import get_db
from app.core.deps import get_current_user, get_optional_user
from app.models import Comment, Follow, Post, PostTag, Reaction, Tag, User
from app.schemas.community import CommentIn, PostIn, PostUpdate
from app.services import gamification as G
from app.services import posts as S
from app.services import profiles as P
from app.services.notifications import notify

router = APIRouter(tags=["community"])

COLLAB = ("collab_build", "collab_study")


def _post_or_404(db: Session, post_id: int, viewer: User | None, *, for_write: bool = False) -> Post:
    post = db.get(Post, post_id)
    if not post or post.status == "removed":
        raise HTTPException(404, "Post not found")
    if post.author_id in S.hidden_author_ids(db, viewer):
        raise HTTPException(404, "Post not found")
    if post.status == "hidden" and not (viewer and (viewer.id == post.author_id or viewer.role == "admin")):
        raise HTTPException(404, "Post not found")
    return post


def _list(db: Session, viewer: User | None, *, types, q, tag, status, following, author, page, limit) -> dict:
    stmt = select(Post).where(Post.status.in_(("open", "closed")))
    if types:
        stmt = stmt.where(Post.type.in_(types))
    if status in ("open", "closed"):
        stmt = stmt.where(Post.status == status)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(Post.title).like(like), func.lower(Post.body).like(like)))
    for t in S.normalize_tags(tag or []):
        sub = select(PostTag.post_id).join(Tag, Tag.id == PostTag.tag_id).where(Tag.slug == t)
        stmt = stmt.where(Post.id.in_(sub))
    if following:
        if not viewer:
            raise HTTPException(401, "Sign in to see posts from people you follow")
        stmt = stmt.where(Post.author_id.in_(select(Follow.followee_id).where(Follow.follower_id == viewer.id)))
    if author:
        stmt = stmt.where(Post.author_id == P.user_by_username(db, author).id)
    hidden = S.hidden_author_ids(db, viewer)
    if hidden:
        stmt = stmt.where(Post.author_id.not_in(hidden))
    rows = db.scalars(stmt.order_by(Post.created_at.desc(), Post.id.desc())
                      .offset((page - 1) * limit).limit(limit + 1)).all()
    return {"posts": [S.serialize_post(db, p, viewer) for p in rows[:limit]],
            "next_page": page + 1 if len(rows) > limit else None}


# ---- posts ----------------------------------------------------------------------------
@router.post("/posts", status_code=201, dependencies=[Depends(ratelimit.limit("post", 10, 3600))])
def create_post(body: PostIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    post = Post(author_id=user.id, type=body.type, title=body.title, body=body.body,
                timezone_hint=body.timezone_hint, status="open")
    db.add(post)
    db.flush()
    S.set_post_tags(db, post, body.tags)
    G.award_xp(db, user.id, "post_created", "post", post.id)
    G.record_activity(db, user.id)
    G.evaluate_progress(db, user.id)
    db.commit()
    return S.serialize_post(db, post, user, full=True)


@router.get("/posts")
def list_posts(
    type: list[str] | None = Query(default=None), q: str | None = None,
    tag: list[str] | None = Query(default=None), status: str | None = None,
    following: bool = False, author: str | None = None,
    page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=50),
    viewer: User | None = Depends(get_optional_user), db: Session = Depends(get_db),
):
    if type and any(t not in C.POST_TYPES for t in type):
        raise HTTPException(422, "Unknown post type")
    return _list(db, viewer, types=type, q=q, tag=tag, status=status, following=following,
                 author=author, page=page, limit=limit)


@router.get("/board")
def board(
    type: list[str] | None = Query(default=None), q: str | None = None,
    tag: list[str] | None = Query(default=None), status: str = "open",
    page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=50),
    viewer: User | None = Depends(get_optional_user), db: Session = Depends(get_db),
):
    """Collaboration & help board: requests and offers only."""
    types = [t for t in (type or C.BOARD_TYPES) if t in C.BOARD_TYPES] or list(C.BOARD_TYPES)
    return _list(db, viewer, types=types, q=q, tag=tag, status=status if status != "all" else None,
                 following=False, author=None, page=page, limit=limit)


@router.get("/posts/{post_id}")
def get_post(post_id: int, viewer: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    return S.serialize_post(db, _post_or_404(db, post_id, viewer), viewer, full=True)


@router.patch("/posts/{post_id}")
def edit_post(post_id: int, body: PostUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    post = _post_or_404(db, post_id, user)
    if post.author_id != user.id:
        raise HTTPException(403, "Only the author can edit this post")
    data = body.model_dump(exclude_unset=True)
    for k in ("title", "body", "timezone_hint"):
        if k in data and data[k] is not None:
            setattr(post, k, data[k].strip() if k != "timezone_hint" else data[k])
    if data.get("tags") is not None:
        S.set_post_tags(db, post, data["tags"])
    post.updated_at = datetime.now(timezone.utc)
    db.commit()
    return S.serialize_post(db, post, user, full=True)


@router.delete("/posts/{post_id}", status_code=204)
def delete_post(post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    post = _post_or_404(db, post_id, user)
    if post.author_id != user.id and user.role != "admin":
        raise HTTPException(403, "Not allowed")
    post.status = "removed"
    db.commit()


@router.post("/posts/{post_id}/status")
def set_status(post_id: int, closed: bool, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Mark a request fulfilled (closed) or reopen it. Only for help/collaboration types."""
    post = _post_or_404(db, post_id, user)
    if post.author_id != user.id:
        raise HTTPException(403, "Only the author can change this")
    if post.type not in C.CLOSABLE_TYPES:
        raise HTTPException(400, "Only requests and offers can be closed")
    if post.status == "hidden":
        raise HTTPException(400, "This post is under review")
    if closed and post.status == "open":
        post.status, post.closed_at = "closed", datetime.now(timezone.utc)
        helped = db.scalar(select(func.count(Comment.id)).where(
            Comment.post_id == post.id, Comment.author_id != user.id, Comment.status == "visible"))
        if helped:  # XP only if someone actually responded: closing an empty request earns nothing
            G.award_xp(db, user.id, "request_fulfilled", "post", post.id)
            G.grant_badge(db, user.id, "collaborator")
    elif not closed and post.status == "closed":
        post.status, post.closed_at = "open", None
    db.commit()
    return S.serialize_post(db, post, user, full=True)


# ---- comments ---------------------------------------------------------------------------------
@router.get("/posts/{post_id}/comments")
def list_comments(post_id: int, viewer: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    _post_or_404(db, post_id, viewer)
    hidden = S.hidden_author_ids(db, viewer)
    stmt = select(Comment).where(Comment.post_id == post_id, Comment.status != "hidden")
    if hidden:
        stmt = stmt.where(Comment.author_id.not_in(hidden))
    rows = db.scalars(stmt.order_by(Comment.created_at, Comment.id)).all()
    return {"comments": [S.serialize_comment(db, c, viewer) for c in rows]}


@router.post("/posts/{post_id}/comments", status_code=201,
             dependencies=[Depends(ratelimit.limit("comment", 30, 3600))])
def add_comment(post_id: int, body: CommentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    post = _post_or_404(db, post_id, user)
    if post.status != "open" and post.type in C.CLOSABLE_TYPES:
        raise HTTPException(400, "This request is closed")
    if P.is_blocked_either_way(db, user.id, post.author_id):
        raise HTTPException(403, "You can't comment on this post")
    parent = None
    if body.parent_id:
        parent = db.get(Comment, body.parent_id)
        if not parent or parent.post_id != post_id or parent.status != "visible":
            raise HTTPException(404, "Parent comment not found")
        if parent.parent_id:  # one level of nesting keeps threads readable
            parent = db.get(Comment, parent.parent_id)
    c = Comment(post_id=post_id, author_id=user.id, parent_id=parent.id if parent else None, body=body.body)
    db.add(c)
    db.flush()
    kind = "collab_response" if post.type in C.BOARD_TYPES else "comment"
    notify(db, user_id=post.author_id, kind=kind, actor_id=user.id, ref_type="comment", ref_id=c.id, post_id=post.id)
    if parent and parent.author_id != post.author_id:
        notify(db, user_id=parent.author_id, kind="reply", actor_id=user.id, ref_type="comment", ref_id=c.id,
               post_id=post.id)
    if post.author_id != user.id:  # commenting on your own post earns nothing: no self-farming
        G.award_xp(db, user.id, "comment_created", "comment", c.id)
    G.record_activity(db, user.id)
    G.evaluate_progress(db, user.id)
    db.commit()
    return S.serialize_comment(db, c, user)


@router.delete("/comments/{comment_id}", status_code=204)
def delete_comment(comment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Comment, comment_id)
    if not c or c.status == "removed":
        raise HTTPException(404, "Comment not found")
    if c.author_id != user.id and user.role != "admin":
        raise HTTPException(403, "Not allowed")
    c.status = "removed"
    db.commit()


# ---- upvotes (toggle) -----------------------------------------------------------------------------------
def _toggle_upvote(db: Session, user: User, target_type: str, target, post_id: int) -> dict:
    if target.author_id == user.id:
        raise HTTPException(400, "You can't upvote your own content")
    existing = db.scalar(select(Reaction).where(
        Reaction.user_id == user.id, Reaction.target_type == target_type, Reaction.target_id == target.id))
    if existing:
        db.delete(existing)
        G.remove_reputation(db, user.id, target_type, target.id)
        G.revoke_xp(db, target.author_id, "upvote_received", f"{target_type}:{user.id}", target.id)
        upvoted = False
    else:
        db.add(Reaction(user_id=user.id, target_type=target_type, target_id=target.id))
        db.flush()
        G.add_reputation(db, target.author_id, user, target_type, target.id)
        # XP for the author is keyed by voter so a voter can never pay the same author twice per object
        G.award_xp(db, target.author_id, "upvote_received", f"{target_type}:{user.id}", target.id)
        notify(db, user_id=target.author_id, kind="upvote", actor_id=user.id, ref_type=target_type,
               ref_id=target.id, post_id=post_id)
        G.evaluate_progress(db, target.author_id)
        upvoted = True
    db.commit()
    return {"upvoted": upvoted, "upvotes": S.upvote_count(db, target_type, target.id)}


@router.post("/posts/{post_id}/upvote", dependencies=[Depends(ratelimit.limit("vote", 120, 3600))])
def upvote_post(post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _toggle_upvote(db, user, "post", _post_or_404(db, post_id, user), post_id)


@router.post("/comments/{comment_id}/upvote", dependencies=[Depends(ratelimit.limit("vote", 120, 3600))])
def upvote_comment(comment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Comment, comment_id)
    if not c or c.status != "visible":
        raise HTTPException(404, "Comment not found")
    _post_or_404(db, c.post_id, user)
    return _toggle_upvote(db, user, "comment", c, c.post_id)
