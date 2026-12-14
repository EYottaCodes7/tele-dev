"""Profile assembly with explicit audience control ("view as others see you")."""
from __future__ import annotations

import os
import re
import secrets
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    ActivityDay, Block, Bookmark, Comment, Experience, Follow, Notification, Post, Profile,
    ProfileLink, Project, Skill, User, UserBadge, UserSkill, XPEvent, ReputationEvent, Reaction,
)
from app.services import gamification as G

Audience = Literal["owner", "member", "public"]


def slugify_skill(name: str) -> str:
    return re.sub(r"[^a-z0-9+#.\-]+", "-", name.lower()).strip("-")[:48] or "x"


def get_or_create_skill(db: Session, name: str) -> Skill:
    slug = slugify_skill(name)
    s = db.scalar(select(Skill).where(Skill.slug == slug))
    if not s:
        s = Skill(slug=slug, name=name[:48])
        db.add(s)
        db.flush()
    return s


def set_skills(db: Session, user_id: int, kind: str, names: list[str]) -> None:
    db.execute(delete(UserSkill).where(UserSkill.user_id == user_id, UserSkill.kind == kind))
    for n in names:
        sk = get_or_create_skill(db, n)
        db.add(UserSkill(user_id=user_id, skill_id=sk.id, kind=kind))
    db.flush()


def user_by_username(db: Session, username: str) -> User:
    u = db.scalar(select(User).where(User.username == username.lower(), User.is_active.is_(True)))
    if not u:
        raise HTTPException(404, "User not found")
    return u


def is_blocked_either_way(db: Session, a: int | None, b: int) -> bool:
    if a is None:
        return False
    return bool(db.scalar(select(Block.id).where(
        ((Block.blocker_id == a) & (Block.blocked_id == b)) | ((Block.blocker_id == b) & (Block.blocked_id == a))
    )))


def audience_for(viewer: User | None, target: User) -> Audience:
    if viewer and viewer.id == target.id:
        return "owner"
    return "member" if viewer else "public"


def visible_to(profile: Profile, audience: Audience) -> bool:
    if audience == "owner":
        return True
    if profile.visibility == "public":
        return True
    return profile.visibility == "members" and audience == "member"


def counts(db: Session, user_id: int) -> dict:
    return {
        "followers": db.scalar(select(func.count(Follow.id)).where(Follow.followee_id == user_id)),
        "following": db.scalar(select(func.count(Follow.id)).where(Follow.follower_id == user_id)),
    }


def card(db: Session, user: User) -> dict:
    """Small, safe summary used in lists (posts, comments, directory)."""
    p = user.profile
    return {
        "username": user.username,
        "display_name": p.display_name if p else user.username,
        "headline": p.headline if p else None,
        "avatar_url": p.avatar_url if p else None,
        "reputation": G.reputation(db, user.id),
    }


def build_profile(db: Session, target: User, viewer: User | None, audience: Audience) -> dict:
    """`audience` may be *narrower* than the viewer's real status: the owner can preview
    their page as a member or as a stranger."""
    p = target.profile
    if not visible_to(p, audience):
        if audience == "owner":  # unreachable, owner always sees
            pass
        return {"visible": False, "username": target.username,
                "reason": "This profile is private." if p.visibility == "private"
                else "This profile is only visible to signed-in members."}

    owner = audience == "owner"
    skills = db.scalars(select(UserSkill).where(UserSkill.user_id == target.id)).all()
    out: dict = {
        "visible": True,
        "audience": audience,
        "id": target.id,  # needed to report a user; ids are not sensitive (usernames are public)
        "username": target.username,
        "display_name": p.display_name,
        "headline": p.headline,
        "bio": p.bio,
        "location": p.location,
        "avatar_url": p.avatar_url,
        "banner_url": p.banner_url,
        "years_experience": p.years_experience,
        "joined_at": target.created_at,
        "skills": [s.skill.name for s in skills if s.kind == "skill"],
        "interests": [s.skill.name for s in skills if s.kind == "interest"],
        "links": [{"id": l.id, "kind": l.kind, "url": l.url}
                  for l in db.scalars(select(ProfileLink).where(ProfileLink.user_id == target.id))],
        "projects": [
            {"id": x.id, "title": x.title, "description": x.description, "url": x.url, "repo_url": x.repo_url}
            for x in db.scalars(select(Project).where(Project.user_id == target.id).order_by(Project.created_at.desc()))
        ],
        "stats": G.stats_for(db, target.id),
        "badges": G.badges_for(db, target.id),
        **counts(db, target.id),
        "has_resume_file": bool(p.resume_path) and (owner or p.resume_public),
        "open_to_help": p.open_to_help if (owner or p.show_right_now) else None,
    }
    if owner:  # the owner's own privacy switches; never included for any other audience
        out["settings"] = {
            "visibility": p.visibility, "show_right_now": p.show_right_now, "show_experience": p.show_experience,
            "show_activity": p.show_activity, "allow_contact": p.allow_contact, "resume_public": p.resume_public,
        }
    if owner or p.show_right_now:
        out["right_now"] = {"learning": p.currently_learning, "building": p.currently_building,
                            "seeking": p.seeking, "open_to_help": p.open_to_help}
    if owner or p.show_experience:
        out["experience"] = [
            {"id": e.id, "title": e.title, "company": e.company, "start_year": e.start_year,
             "end_year": e.end_year, "description": e.description}
            for e in db.scalars(select(Experience).where(Experience.user_id == target.id)
                                .order_by(Experience.start_year.desc().nullslast()))
        ]
    if owner or p.show_activity:
        posts = db.scalars(select(Post).where(Post.author_id == target.id, Post.status.in_(("open", "closed")))
                           .order_by(Post.created_at.desc()).limit(5)).all()
        comments = db.execute(
            select(Comment, Post.title).join(Post, Post.id == Comment.post_id)
            .where(Comment.author_id == target.id, Comment.status == "visible", Post.status.in_(("open", "closed")))
            .order_by(Comment.created_at.desc()).limit(5)
        ).all()
        out["activity"] = {
            "posts": [{"id": x.id, "title": x.title, "type": x.type, "created_at": x.created_at} for x in posts],
            "comments": [{"id": c.id, "post_id": c.post_id, "post_title": t, "body": c.body[:200],
                          "created_at": c.created_at} for c, t in comments],
        }
    if viewer and viewer.id != target.id:
        out["viewer"] = {
            "is_following": bool(db.scalar(select(Follow.id).where(
                Follow.follower_id == viewer.id, Follow.followee_id == target.id))),
            "is_blocked": bool(db.scalar(select(Block.id).where(
                Block.blocker_id == viewer.id, Block.blocked_id == target.id))),
        }
    return out


def delete_account(db: Session, user: User) -> None:
    """Anonymise + remove personal data. Public posts/comments stay as '[deleted]' stubs so
    threads remain readable; nothing identifying is retained."""
    uid = user.id
    p = user.profile
    if p and p.resume_path:
        try:
            os.remove(p.resume_path)
        except OSError:
            pass
    for model in (ProfileLink, Project, Experience, UserSkill, Bookmark, UserBadge, XPEvent, ActivityDay):
        db.execute(delete(model).where(model.user_id == uid))
    db.execute(delete(Follow).where((Follow.follower_id == uid) | (Follow.followee_id == uid)))
    db.execute(delete(Block).where((Block.blocker_id == uid) | (Block.blocked_id == uid)))
    db.execute(delete(Notification).where((Notification.user_id == uid) | (Notification.actor_id == uid)))
    db.execute(delete(Reaction).where(Reaction.user_id == uid))
    db.execute(delete(ReputationEvent).where(ReputationEvent.voter_id == uid))
    for post in db.scalars(select(Post).where(Post.author_id == uid)):
        post.title, post.body, post.status = "[deleted]", "[deleted]", "removed"
    for c in db.scalars(select(Comment).where(Comment.author_id == uid)):
        c.body, c.status = "[deleted]", "removed"
    if p:
        p.display_name, p.headline, p.bio, p.location = "Deleted user", None, None, None
        p.avatar_url = p.banner_url = p.resume_path = None
        p.currently_learning = p.currently_building = p.seeking = None
        p.visibility = "private"
    user.email = None
    user.telegram_id = None
    user.password_hash = None
    user.username = f"deleted-{uid}"
    user.is_active = False
    db.flush()
