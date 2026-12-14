"""XP, reputation, badges, streaks. All rules come from app.constants so they stay transparent."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import constants as C
from app.core.config import get_settings
from app.models import (
    ActivityDay,
    Comment,
    Post,
    Profile,
    ProfileLink,
    Project,
    ReputationEvent,
    User,
    UserBadge,
    UserSkill,
    XPEvent,
)
from app.models.base import utcnow


# --- XP ----------------------------------------------------------------------------
def award_xp(db: Session, user_id: int, kind: str, ref_type: str = "", ref_id: int = 0) -> int:
    """Grant XP for `kind` if rules allow. Returns points granted (0 if capped/duplicate)."""
    rule = C.XP_RULES[kind]
    exists = db.scalar(
        select(XPEvent.id).where(
            XPEvent.user_id == user_id, XPEvent.kind == kind,
            XPEvent.ref_type == ref_type, XPEvent.ref_id == ref_id,
        )
    )
    if exists:
        return 0
    if rule.get("once") and db.scalar(
        select(XPEvent.id).where(XPEvent.user_id == user_id, XPEvent.kind == kind)
    ):
        return 0
    cap = rule.get("daily_cap")
    if cap is not None:
        start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today = db.scalar(
            select(func.count(XPEvent.id)).where(
                XPEvent.user_id == user_id, XPEvent.kind == kind, XPEvent.created_at >= start
            )
        )
        if today >= cap:
            return 0
    db.add(XPEvent(user_id=user_id, kind=kind, points=rule["points"], ref_type=ref_type, ref_id=ref_id))
    db.flush()
    return rule["points"]


def revoke_xp(db: Session, user_id: int, kind: str, ref_type: str, ref_id: int) -> None:
    ev = db.scalar(
        select(XPEvent).where(
            XPEvent.user_id == user_id, XPEvent.kind == kind,
            XPEvent.ref_type == ref_type, XPEvent.ref_id == ref_id,
        )
    )
    if ev:
        db.delete(ev)
        db.flush()


def total_xp(db: Session, user_id: int) -> int:
    return db.scalar(select(func.coalesce(func.sum(XPEvent.points), 0)).where(XPEvent.user_id == user_id)) or 0


def level_for(xp: int) -> int:
    return xp // C.LEVEL_STEP + 1


# --- Reputation ----------------------------------------------------------------------
def add_reputation(db: Session, author_id: int, voter: User, target_type: str, target_id: int) -> bool:
    """Record trust points for an upvote. Returns True if points were granted."""
    if author_id == voter.id:
        return False
    age = utcnow() - voter.created_at
    if age < timedelta(hours=get_settings().rep_min_voter_age_hours):
        return False  # brand-new accounts can't move reputation (anti-sockpuppet)
    already = db.scalar(
        select(func.coalesce(func.sum(ReputationEvent.points), 0)).where(
            ReputationEvent.author_id == author_id, ReputationEvent.voter_id == voter.id
        )
    )
    if already >= C.REPUTATION_RULES["max_points_per_voter_per_author"]:
        return False  # anti-brigading cap
    pts = C.REPUTATION_RULES["post_upvote" if target_type == "post" else "comment_upvote"]
    db.add(ReputationEvent(author_id=author_id, voter_id=voter.id, target_type=target_type,
                           target_id=target_id, points=pts))
    db.flush()
    return True


def remove_reputation(db: Session, voter_id: int, target_type: str, target_id: int) -> None:
    ev = db.scalar(
        select(ReputationEvent).where(
            ReputationEvent.voter_id == voter_id,
            ReputationEvent.target_type == target_type,
            ReputationEvent.target_id == target_id,
        )
    )
    if ev:
        db.delete(ev)
        db.flush()


def reputation(db: Session, user_id: int) -> int:
    return db.scalar(
        select(func.coalesce(func.sum(ReputationEvent.points), 0)).where(ReputationEvent.author_id == user_id)
    ) or 0


# --- Streaks (contribution days only; no XP attached, no reading tracking) --------------
def record_activity(db: Session, user_id: int) -> None:
    today = utcnow().date()
    if not db.scalar(select(ActivityDay.id).where(ActivityDay.user_id == user_id, ActivityDay.day == today)):
        db.add(ActivityDay(user_id=user_id, day=today))
        db.flush()


def current_streak(db: Session, user_id: int, today: date | None = None) -> int:
    today = today or utcnow().date()
    days = set(db.scalars(select(ActivityDay.day).where(ActivityDay.user_id == user_id)))
    cursor = today if today in days else today - timedelta(days=1)
    n = 0
    while cursor in days:
        n += 1
        cursor -= timedelta(days=1)
    return n


# --- Profile completeness & badges --------------------------------------------------------
def profile_is_complete(db: Session, user_id: int) -> bool:
    p = db.get(Profile, user_id)
    if not p or not p.bio or not p.headline:
        return False
    skills = db.scalar(select(func.count(UserSkill.id)).where(UserSkill.user_id == user_id, UserSkill.kind == "skill"))
    evidence = db.scalar(select(func.count(Project.id)).where(Project.user_id == user_id)) + db.scalar(
        select(func.count(ProfileLink.id)).where(ProfileLink.user_id == user_id)
    )
    return skills >= 3 and evidence >= 1


def grant_badge(db: Session, user_id: int, key: str) -> bool:
    if db.scalar(select(UserBadge.id).where(UserBadge.user_id == user_id, UserBadge.badge_key == key)):
        return False
    db.add(UserBadge(user_id=user_id, badge_key=key))
    db.flush()
    return True


def evaluate_progress(db: Session, user_id: int) -> list[str]:
    """Re-check every rule that could newly apply. Idempotent; call after meaningful actions."""
    new: list[str] = []
    if profile_is_complete(db, user_id):
        award_xp(db, user_id, "profile_completed", "user", user_id)
        if grant_badge(db, user_id, "profile_complete"):
            new.append("profile_complete")
    if db.scalar(select(func.count(Post.id)).where(Post.author_id == user_id, Post.status != "removed")) >= 1:
        if grant_badge(db, user_id, "first_post"):
            new.append("first_post")
    if db.scalar(select(func.count(Comment.id)).where(Comment.author_id == user_id, Comment.status != "removed")) >= 10:
        if grant_badge(db, user_id, "conversationalist"):
            new.append("conversationalist")
    if reputation(db, user_id) >= 10 and grant_badge(db, user_id, "trusted_contributor"):
        new.append("trusted_contributor")
    return new


def badges_for(db: Session, user_id: int) -> list[dict]:
    rows = db.scalars(select(UserBadge).where(UserBadge.user_id == user_id).order_by(UserBadge.awarded_at))
    return [
        {"key": b.badge_key, **C.BADGES.get(b.badge_key, {"name": b.badge_key, "description": ""}),
         "awarded_at": b.awarded_at}
        for b in rows
    ]


def stats_for(db: Session, user_id: int) -> dict:
    xp = total_xp(db, user_id)
    return {
        "xp": xp,
        "level": level_for(xp),
        "xp_to_next_level": C.LEVEL_STEP - (xp % C.LEVEL_STEP),
        "reputation": reputation(db, user_id),
        "streak_days": current_streak(db, user_id),
    }
