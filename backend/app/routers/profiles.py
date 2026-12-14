from __future__ import annotations

import os
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import get_current_user, get_optional_user
from app.models import Experience, Profile, ProfileLink, Project, Skill, User, UserSkill
from app.schemas.user import ExperienceIn, LinkIn, ProfileUpdate, ProjectIn, SkillsIn
from app.services import gamification as G
from app.services import profiles as P

router = APIRouter(tags=["profiles"])


# ---- own profile ---------------------------------------------------------------------
@router.get("/me/profile")
def my_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return P.build_profile(db, user, user, "owner")


@router.patch("/me/profile")
def update_profile(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_unset=True).items():
        if k == "display_name" and v is None:
            continue
        setattr(user.profile, k, v)
    db.flush()
    G.evaluate_progress(db, user.id)
    db.commit()
    return P.build_profile(db, user, user, "owner")


@router.put("/me/skills")
def put_skills(body: SkillsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    P.set_skills(db, user.id, "skill", body.skills)
    P.set_skills(db, user.id, "interest", body.interests)
    G.evaluate_progress(db, user.id)
    db.commit()
    return {"skills": body.skills, "interests": body.interests}


def _owned(db: Session, model, item_id: int, user: User):
    obj = db.get(model, item_id)
    if not obj or obj.user_id != user.id:
        raise HTTPException(404, "Not found")
    return obj


@router.post("/me/links", status_code=201)
def add_link(body: LinkIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if db.scalar(select(func.count(ProfileLink.id)).where(ProfileLink.user_id == user.id)) >= 12:
        raise HTTPException(400, "Link limit reached (12)")
    if db.scalar(select(ProfileLink.id).where(ProfileLink.user_id == user.id, ProfileLink.kind == body.kind,
                                              ProfileLink.url == body.url)):
        raise HTTPException(409, "Link already added")
    link = ProfileLink(user_id=user.id, kind=body.kind, url=body.url)
    db.add(link)
    db.flush()
    G.evaluate_progress(db, user.id)
    db.commit()
    return {"id": link.id, "kind": link.kind, "url": link.url}


@router.delete("/me/links/{link_id}", status_code=204)
def delete_link(link_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, ProfileLink, link_id, user))
    db.commit()


@router.post("/me/projects", status_code=201)
def add_project(body: ProjectIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if db.scalar(select(func.count(Project.id)).where(Project.user_id == user.id)) >= 30:
        raise HTTPException(400, "Project limit reached (30)")
    pr = Project(user_id=user.id, **body.model_dump())
    db.add(pr)
    db.flush()
    G.evaluate_progress(db, user.id)
    db.commit()
    return {"id": pr.id, **body.model_dump()}


@router.put("/me/projects/{pid}")
def edit_project(pid: int, body: ProjectIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pr = _owned(db, Project, pid, user)
    for k, v in body.model_dump().items():
        setattr(pr, k, v)
    db.commit()
    return {"id": pr.id, **body.model_dump()}


@router.delete("/me/projects/{pid}", status_code=204)
def delete_project(pid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, Project, pid, user))
    db.commit()


@router.post("/me/experience", status_code=201)
def add_experience(body: ExperienceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.start_year and body.end_year and body.end_year < body.start_year:
        raise HTTPException(422, "end_year cannot be before start_year")
    if db.scalar(select(func.count(Experience.id)).where(Experience.user_id == user.id)) >= 20:
        raise HTTPException(400, "Experience limit reached (20)")
    ex = Experience(user_id=user.id, **body.model_dump())
    db.add(ex)
    db.commit()
    return {"id": ex.id, **body.model_dump()}


@router.delete("/me/experience/{eid}", status_code=204)
def delete_experience(eid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, Experience, eid, user))
    db.commit()


# ---- resume (private file; PDF only) ---------------------------------------------------
@router.post("/me/resume", status_code=201)
async def upload_resume(file: UploadFile = File(...), user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    s = get_settings()
    data = await file.read(s.max_resume_bytes + 1)
    if len(data) > s.max_resume_bytes:
        raise HTTPException(413, f"File too large (max {s.max_resume_bytes // 1024 // 1024} MB)")
    if not data.startswith(b"%PDF-"):  # check content, not the client-supplied name/type
        raise HTTPException(415, "Only PDF files are accepted")
    folder = os.path.join(s.upload_dir, "resumes")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{uuid.uuid4().hex}.pdf")  # server-chosen name
    with open(path, "wb") as f:
        f.write(data)
    old = user.profile.resume_path
    user.profile.resume_path = path
    db.commit()
    if old and os.path.exists(old):
        os.remove(old)
    return {"uploaded": True, "size": len(data), "public": user.profile.resume_public}


@router.delete("/me/resume", status_code=204)
def delete_resume(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = user.profile
    if p.resume_path and os.path.exists(p.resume_path):
        os.remove(p.resume_path)
    p.resume_path = None
    db.commit()


@router.get("/users/{username}/resume")
def download_resume(username: str, viewer: User | None = Depends(get_optional_user),
                    db: Session = Depends(get_db)):
    target = P.user_by_username(db, username)
    aud = P.audience_for(viewer, target)
    p = target.profile
    allowed = p.resume_path and P.visible_to(p, aud) and (aud == "owner" or (p.resume_public and viewer))
    if not allowed or not os.path.exists(p.resume_path):
        raise HTTPException(404, "No resume available")  # same answer whether absent or private
    return FileResponse(p.resume_path, media_type="application/pdf",
                        filename=f"{target.username}-resume.pdf",
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


# ---- viewing other people ------------------------------------------------------------------
@router.get("/users/{username}")
def view_profile(
    username: str,
    preview: Literal["member", "public"] | None = Query(default=None, description="owner-only: see your page as others do"),
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    target = P.user_by_username(db, username)
    if P.is_blocked_either_way(db, viewer.id if viewer else None, target.id):
        raise HTTPException(404, "User not found")
    audience = P.audience_for(viewer, target)
    if preview:
        if audience != "owner":
            raise HTTPException(403, "Preview is only available for your own profile")
        audience = preview
    out = P.build_profile(db, target, viewer, audience)
    if not out["visible"] and audience != "owner" and not preview:
        raise HTTPException(404, "User not found")  # don't confirm private profiles exist
    return out


@router.get("/users")
def directory(
    q: str | None = None, skill: str | None = None, open_to_help: bool | None = None,
    page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=50),
    viewer: User | None = Depends(get_optional_user), db: Session = Depends(get_db),
):
    """Find developers. Only profiles the viewer is allowed to see are listed."""
    vis = ("public", "members") if viewer else ("public",)
    stmt = select(User).join(Profile, Profile.user_id == User.id).where(
        User.is_active.is_(True), Profile.visibility.in_(vis))
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(User.username).like(like), func.lower(Profile.display_name).like(like),
                              func.lower(Profile.headline).like(like)))
    if skill:
        sub = select(UserSkill.user_id).join(Skill, Skill.id == UserSkill.skill_id).where(
            Skill.slug == P.slugify_skill(skill))
        stmt = stmt.where(User.id.in_(sub))
    if open_to_help is not None:
        stmt = stmt.where(Profile.open_to_help.is_(open_to_help))
    if viewer:
        from app.models import Block
        blocked = select(Block.blocked_id).where(Block.blocker_id == viewer.id)
        blockers = select(Block.blocker_id).where(Block.blocked_id == viewer.id)
        stmt = stmt.where(User.id.not_in(blocked), User.id.not_in(blockers))
    users = db.scalars(stmt.order_by(User.created_at.desc()).offset((page - 1) * limit).limit(limit + 1)).all()
    has_more = len(users) > limit
    out = []
    for u in users[:limit]:
        c = P.card(db, u)
        c["skills"] = [s.skill.name for s in db.scalars(
            select(UserSkill).where(UserSkill.user_id == u.id, UserSkill.kind == "skill").limit(6))]
        c["open_to_help"] = u.profile.open_to_help if u.profile.show_right_now else None
        out.append(c)
    return {"users": out, "next_page": page + 1 if has_more else None}


@router.get("/skills")
def skill_suggestions(q: str = "", db: Session = Depends(get_db)):
    stmt = select(Skill).order_by(Skill.name).limit(15)
    if q:
        stmt = select(Skill).where(Skill.slug.like(f"{P.slugify_skill(q)}%")).order_by(Skill.name).limit(15)
    return [s.name for s in db.scalars(stmt)]
