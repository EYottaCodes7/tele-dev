from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification, Block


def notify(
    db: Session, *, user_id: int, kind: str, actor_id: int | None,
    ref_type: str | None = None, ref_id: int | None = None, post_id: int | None = None,
) -> Notification | None:
    """Create an in-app notification. Never notifies yourself, never notifies someone who
    blocked the actor, and de-duplicates repeat upvote/follow notifications."""
    if actor_id is not None and actor_id == user_id:
        return None
    if actor_id is not None and db.scalar(
        select(Block.id).where(Block.blocker_id == user_id, Block.blocked_id == actor_id)
    ):
        return None
    if kind in ("upvote", "follow"):
        dup = db.scalar(
            select(Notification.id).where(
                Notification.user_id == user_id, Notification.kind == kind,
                Notification.actor_id == actor_id, Notification.ref_type == ref_type,
                Notification.ref_id == ref_id,
            )
        )
        if dup:
            return None
    n = Notification(user_id=user_id, kind=kind, actor_id=actor_id, ref_type=ref_type,
                     ref_id=ref_id, post_id=post_id)
    db.add(n)
    db.flush()
    return n
