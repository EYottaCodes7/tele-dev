"""Development-only demo data. Everything is labelled as sample data; nothing here is attributed
to a real channel, company, or person."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.ingestion.fixture_adapter import FixtureAdapter
from app.ingestion.service import sync_source
from app.models import (
    Comment, Follow, Post, Profile, ProfileLink, Project, Reaction, Source, User,
)
from app.models.base import utcnow
from app.services import gamification as G
from app.services import posts as PS
from app.services import profiles as P

DEMO_PASSWORD = "demo-password-1"

PEOPLE = [
    dict(u="selam_dev", name="Selam T. (sample)", headline="Backend engineer · FastAPI & PostgreSQL", loc="Addis Ababa",
         bio="Sample profile. Builds APIs and mentors junior developers.", skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
         learning="Rust", building="A payments API", seeking="A frontend partner", helper=True),
    dict(u="dawit_codes", name="Dawit M. (sample)", headline="Frontend developer · React & TypeScript", loc="Bahir Dar",
         bio="Sample profile. Likes accessible, fast interfaces.", skills=["React", "TypeScript", "CSS", "Next.js"],
         learning="Accessibility", building="A design system", seeking=None, helper=True),
    dict(u="hana_ml", name="Hana B. (sample)", headline="ML engineer · NLP for Amharic", loc="Addis Ababa",
         bio="Sample profile. Works on Ge'ez-script text models.", skills=["Python", "PyTorch", "NLP"],
         learning="LLM evaluation", building="An Amharic tokenizer", seeking="Study partner for ML papers", helper=False),
    dict(u="yonas_mobile", name="Yonas K. (sample)", headline="Mobile developer · Flutter", loc="Hawassa",
         bio="Sample profile.", skills=["Flutter", "Dart", "Firebase"], learning=None, building=None, seeking=None, helper=False),
]


def seed_demo(db: Session) -> str:
    if db.scalar(select(User.id).where(User.username == PEOPLE[0]["u"])):
        return "Demo data already present."
    pw = hash_password(DEMO_PASSWORD)
    users: dict[str, User] = {}
    for d in PEOPLE:
        u = User(username=d["u"], email=f"{d['u']}@example.com", password_hash=pw)
        u.profile = Profile(display_name=d["name"], headline=d["headline"], bio=d["bio"], location=d["loc"],
                            currently_learning=d["learning"], currently_building=d["building"], seeking=d["seeking"],
                            open_to_help=d["helper"], onboarded=True, allow_contact=False)
        db.add(u)
        db.flush()
        G.grant_badge(db, u.id, "welcome")
        P.set_skills(db, u.id, "skill", d["skills"])
        db.add(ProfileLink(user_id=u.id, kind="github", url=f"https://github.com/example-{d['u']}"))
        db.add(Project(user_id=u.id, title=f"Sample project by {d['u']}", description="Placeholder project for the demo."))
        users[d["u"]] = u
    db.flush()

    def post(author, type_, title, body, tags, hours_ago):
        p = Post(author_id=users[author].id, type=type_, title=title, body=body, status="open",
                 created_at=utcnow() - timedelta(hours=hours_ago))
        db.add(p)
        db.flush()
        PS.set_post_tags(db, p, tags)
        G.award_xp(db, users[author].id, "post_created", "post", p.id)
        G.record_activity(db, users[author].id)
        return p

    p1 = post("selam_dev", "collab_build", "Looking for a frontend partner for a small payments dashboard (sample)",
              "Sample post. I have the API ready and need someone comfortable with React to build the dashboard together.",
              ["react", "fastapi"], 5)
    p2 = post("hana_ml", "collab_study", "Weekly study group: NLP papers (sample)",
              "Sample post. Reading one paper a week and discussing it on Telegram. Beginners welcome.", ["nlp", "ml"], 20)
    p3 = post("dawit_codes", "question", "How do you structure a design system in a small team? (sample)",
              "Sample post. We have three developers and no designer. What has worked for you?", ["react", "design"], 30)
    post("yonas_mobile", "discussion", "Flutter vs React Native in 2026 for low-bandwidth markets (sample)",
         "Sample post. Curious how others weigh bundle size and offline support.", ["flutter", "mobile"], 50)
    db.add(Comment(post_id=p1.id, author_id=users["dawit_codes"].id, body="Sample comment: I can help, DM me.",
                   created_at=utcnow() - timedelta(hours=3)))
    db.add(Comment(post_id=p3.id, author_id=users["selam_dev"].id, body="Sample comment: start with tokens and one shared button.",
                   created_at=utcnow() - timedelta(hours=28)))
    db.add(Reaction(user_id=users["dawit_codes"].id, target_type="post", target_id=p1.id))
    db.add(Follow(follower_id=users["dawit_codes"].id, followee_id=users["selam_dev"].id))
    db.flush()
    for u in users.values():
        G.evaluate_progress(db, u.id)

    src = db.scalar(select(Source).where(Source.handle == "teledev_demo"))
    if not src:
        src = Source(kind="telegram", handle="teledev_demo", title="Demo feed (sample data)", access_mode="fixture")
        db.add(src)
        db.flush()
    res = sync_source(db, src, FixtureAdapter())
    db.commit()
    return (f"Seeded {len(users)} demo users (password: {DEMO_PASSWORD}), 4 posts, and {res.created} sample feed items. "
            "All content is labelled as sample data.")
