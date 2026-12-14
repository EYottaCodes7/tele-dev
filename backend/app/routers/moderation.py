from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import constants as C
from app.core import ratelimit
from app.core.db import get_db
from app.core.deps import get_current_user, get_optional_user, require_admin
from app.models import Comment, Feedback, ImportedItem, Post, Report, User
from app.schemas.community import FeedbackIn, ReportIn

router = APIRouter(tags=["moderation"])

_TARGETS = {"post": Post, "comment": Comment, "user": User, "item": ImportedItem}


@router.post("/reports", status_code=201, dependencies=[Depends(ratelimit.limit("report", 20, 3600))])
def report(body: ReportIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    target = db.get(_TARGETS[body.target_type], body.target_id)
    if not target:
        raise HTTPException(404, "Nothing to report")
    if body.target_type == "user" and body.target_id == user.id:
        raise HTTPException(400, "You can't report yourself")
    if body.target_type in ("post", "comment") and target.author_id == user.id:
        raise HTTPException(400, "You can't report your own content; delete it instead")
    if db.scalar(select(Report.id).where(Report.reporter_id == user.id, Report.target_type == body.target_type,
                                         Report.target_id == body.target_id)):
        return {"reported": True, "already": True}
    db.add(Report(reporter_id=user.id, target_type=body.target_type, target_id=body.target_id,
                  reason=body.reason, details=body.details))
    db.flush()
    # Several independent reports hide user content *pending review* (admins can restore it).
    if body.target_type in ("post", "comment"):
        n = db.scalar(select(func.count(func.distinct(Report.reporter_id))).where(
            Report.target_type == body.target_type, Report.target_id == body.target_id, Report.status == "open"))
        if n >= C.AUTO_HIDE_REPORT_THRESHOLD:
            if body.target_type == "post" and target.status in ("open", "closed"):
                target.status = "hidden"
            elif body.target_type == "comment" and target.status == "visible":
                target.status = "hidden"
    db.commit()
    return {"reported": True}


@router.post("/feedback", status_code=201, dependencies=[Depends(ratelimit.limit("feedback", 10, 3600))])
def feedback(body: FeedbackIn, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    db.add(Feedback(user_id=user.id if user else None, message=body.message.strip(), contact=body.contact))
    db.commit()
    return {"received": True}


@router.get("/gamification/rules")
def rules():
    """Everything shown on the 'how points work' page comes from here."""
    return {
        "xp": {
            "what": "XP measures participation. It is not expertise and not popularity.",
            "level_step": C.LEVEL_STEP,
            "rules": [{"kind": k, "points": v["points"], "daily_cap": v["daily_cap"], "label": v["label"]}
                      for k, v in C.XP_RULES.items()],
            "never_rewarded": ["Reading or scrolling", "Opening the app", "Commenting on your own post",
                               "Upvoting your own content"],
        },
        "reputation": C.REPUTATION_RULES,
        "badges": [{"key": k, **v} for k, v in C.BADGES.items()],
        "streak": "Counts consecutive days on which you posted or commented. It earns no XP and is never shown to others as a ranking.",
    }


# ---- admin: moderation queue -----------------------------------------------------------------
@router.get("/admin/reports")
def admin_reports(status: str = "open", admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Report).where(Report.status == status).order_by(Report.created_at.desc()).limit(100)).all()
    out = []
    for r in rows:
        t = db.get(_TARGETS[r.target_type], r.target_id)
        preview = None
        if isinstance(t, Post):
            preview = {"title": t.title, "body": t.body[:300], "status": t.status}
        elif isinstance(t, Comment):
            preview = {"body": t.body[:300], "status": t.status, "post_id": t.post_id}
        elif isinstance(t, User):
            preview = {"username": t.username}
        elif isinstance(t, ImportedItem):
            preview = {"title": t.title, "status": t.status}
        out.append({"id": r.id, "target_type": r.target_type, "target_id": r.target_id, "reason": r.reason,
                    "details": r.details, "created_at": r.created_at, "preview": preview})
    return {"reports": out}


@router.post("/admin/reports/{report_id}/resolve")
def resolve_report(report_id: int, action: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """action = dismiss (restore content) | remove (take content down)."""
    if action not in ("dismiss", "remove"):
        raise HTTPException(422, "action must be 'dismiss' or 'remove'")
    r = db.get(Report, report_id)
    if not r:
        raise HTTPException(404, "Report not found")
    t = db.get(_TARGETS[r.target_type], r.target_id)
    if t is not None:
        if action == "remove":
            if isinstance(t, Post):
                t.status = "removed"
            elif isinstance(t, Comment):
                t.status = "removed"
            elif isinstance(t, ImportedItem):
                t.status = "hidden"
            elif isinstance(t, User):
                t.is_active = False
        else:
            if isinstance(t, Post) and t.status == "hidden":
                t.status = "open"
            elif isinstance(t, Comment) and t.status == "hidden":
                t.status = "visible"
    now = datetime.now(timezone.utc)
    for rr in db.scalars(select(Report).where(Report.target_type == r.target_type, Report.target_id == r.target_id,
                                              Report.status == "open")):
        rr.status = "actioned" if action == "remove" else "dismissed"
        rr.resolved_by, rr.resolved_at = admin.id, now
    db.commit()
    return {"resolved": True, "action": action}


@router.get("/admin/feedback")
def admin_feedback(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Feedback).order_by(Feedback.created_at.desc()).limit(100))
    return {"feedback": [{"id": f.id, "message": f.message, "contact": f.contact, "created_at": f.created_at,
                          "user_id": f.user_id} for f in rows]}
