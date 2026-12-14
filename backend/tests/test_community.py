from datetime import timedelta

from sqlalchemy import select

from app.core import ratelimit
from app.core.config import get_settings
from app.models import ActivityDay, Notification, User
from app.models.base import utcnow
from app.services import gamification as G


def mk_post(client, h, **over):
    body = {"type": "discussion", "title": "A decent title", "body": "A decent body of text.", "tags": [], **over}
    r = client.post("/api/posts", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def stats(client, h):
    return client.get("/api/me/profile", headers=h).json()["stats"]


# ---- posts ---------------------------------------------------------------------------
def test_post_crud_tags_and_permissions(client, alice, bob):
    p = mk_post(client, alice, tags=["#Python", "python", "FastAPI", "  "])
    assert p["tags"] == ["python", "fastapi"]  # normalised + de-duplicated
    pid = p["id"]
    assert client.patch(f"/api/posts/{pid}", headers=bob, json={"title": "Hijacked title"}).status_code == 403
    edited = client.patch(f"/api/posts/{pid}", headers=alice, json={"title": "Edited title", "tags": ["rust"]}).json()
    assert edited["title"] == "Edited title" and edited["tags"] == ["rust"] and edited["updated_at"]
    assert client.delete(f"/api/posts/{pid}", headers=bob).status_code == 403
    assert client.delete(f"/api/posts/{pid}", headers=alice).status_code == 204
    assert client.get(f"/api/posts/{pid}").status_code == 404


def test_post_validation(client, alice):
    assert client.post("/api/posts", headers=alice, json={"type": "nope", "title": "Valid title", "body": "Valid body text"}).status_code == 422
    assert client.post("/api/posts", headers=alice, json={"type": "discussion", "title": "abc", "body": "Valid body text"}).status_code == 422
    assert client.post("/api/posts", json={"type": "discussion", "title": "Valid title", "body": "Valid body text"}).status_code == 401


def test_list_filters_and_search(client, alice, bob):
    mk_post(client, alice, title="Learning Rust together", tags=["rust"], type="collab_study")
    mk_post(client, bob, title="Django question about ORM", body="How do I optimise this query?", tags=["django"], type="question")
    assert {p["title"] for p in client.get("/api/posts?q=rust").json()["posts"]} == {"Learning Rust together"}
    assert len(client.get("/api/posts?tag=django").json()["posts"]) == 1
    assert len(client.get("/api/posts?type=question").json()["posts"]) == 1
    assert client.get("/api/posts?type=bogus").status_code == 422
    assert client.get("/api/posts?author=alice").json()["posts"][0]["author"]["username"] == "alice"


def test_following_feed_requires_sign_in_and_filters(client, alice, bob):
    mk_post(client, alice, title="Alice writes")
    mk_post(client, bob, title="Bob writes")
    assert client.get("/api/posts?following=true").status_code == 401
    assert client.get("/api/posts?following=true", headers=bob).json()["posts"] == []
    client.post("/api/users/alice/follow", headers=bob)
    titles = [p["title"] for p in client.get("/api/posts?following=true", headers=bob).json()["posts"]]
    assert titles == ["Alice writes"]


# ---- board ---------------------------------------------------------------------------------
def test_board_only_shows_requests_and_offers_and_supports_close(client, alice, bob):
    mk_post(client, alice, type="discussion", title="Just chatting here")
    req = mk_post(client, alice, type="collab_build", title="Need a React dev", tags=["react"])
    posts = client.get("/api/board").json()["posts"]
    assert [p["title"] for p in posts] == ["Need a React dev"]
    assert client.get("/api/board?tag=react").json()["posts"]
    assert client.get("/api/board?tag=vue").json()["posts"] == []
    # only the owner can close; discussions can't be closed
    assert client.post(f"/api/posts/{req['id']}/status?closed=true", headers=bob).status_code == 403
    assert client.post(f"/api/posts/{req['id']}/status?closed=true", headers=alice).json()["status"] == "closed"
    assert client.get("/api/board").json()["posts"] == []  # closed requests leave the default board
    assert len(client.get("/api/board?status=all").json()["posts"]) == 1
    disc = client.get("/api/posts?type=discussion").json()["posts"][0]
    assert client.post(f"/api/posts/{disc['id']}/status?closed=true", headers=alice).status_code == 400
    # a closed request no longer takes new responses, but can be reopened
    assert client.post(f"/api/posts/{req['id']}/comments", headers=bob, json={"body": "I can help!"}).status_code == 400
    assert client.post(f"/api/posts/{req['id']}/status?closed=false", headers=alice).json()["status"] == "open"


def test_contact_is_opt_in_and_members_only(client, alice, bob):
    client.post("/api/me/links", headers=alice, json={"kind": "telegram", "url": "https://t.me/alice_dev"})
    req = mk_post(client, alice, type="question", title="Help with Docker?")
    get = lambda h=None: client.get(f"/api/posts/{req['id']}", headers=h or {}).json()["contact_telegram"]
    assert get() is None and get(bob) is None  # not opted in
    client.patch("/api/me/profile", headers=alice, json={"allow_contact": True})
    assert get() is None  # still hidden from anonymous visitors
    assert get(bob) == "https://t.me/alice_dev"
    client.patch("/api/me/profile", headers=alice, json={"visibility": "private"})
    assert get(bob) is None  # a private profile never leaks contact details


def test_closing_awards_xp_only_if_someone_responded(client, alice, bob):
    empty = mk_post(client, alice, type="question", title="Nobody answered this")
    client.post(f"/api/posts/{empty['id']}/status?closed=true", headers=alice)
    base = stats(client, alice)["xp"]
    assert "collaborator" not in [b["key"] for b in client.get("/api/me/profile", headers=alice).json()["badges"]]
    helped = mk_post(client, alice, type="question", title="Somebody answered this")
    client.post(f"/api/posts/{helped['id']}/comments", headers=bob, json={"body": "Try restarting it."})
    before = stats(client, alice)["xp"]
    client.post(f"/api/posts/{helped['id']}/status?closed=true", headers=alice)
    assert stats(client, alice)["xp"] == before + 15
    # re-opening and re-closing must not pay twice
    client.post(f"/api/posts/{helped['id']}/status?closed=false", headers=alice)
    client.post(f"/api/posts/{helped['id']}/status?closed=true", headers=alice)
    assert stats(client, alice)["xp"] == before + 15
    assert base <= before


# ---- comments ----------------------------------------------------------------------------------
def test_comment_thread_nesting_and_notifications(client, alice, bob, api):
    carol = api.register("carol")
    p = mk_post(client, alice, type="question", title="Need some help here")
    c1 = client.post(f"/api/posts/{p['id']}/comments", headers=bob, json={"body": "First answer"}).json()
    r1 = client.post(f"/api/posts/{p['id']}/comments", headers=carol, json={"body": "Replying", "parent_id": c1["id"]}).json()
    deep = client.post(f"/api/posts/{p['id']}/comments", headers=alice, json={"body": "Deep", "parent_id": r1["id"]}).json()
    assert deep["parent_id"] == c1["id"]  # flattened to one nesting level
    kinds = lambda h: [n["kind"] for n in client.get("/api/notifications", headers=h).json()["notifications"]]
    assert kinds(alice).count("collab_response") == 2  # bob + carol answered a request
    assert "reply" in kinds(bob)  # carol replied to bob
    assert client.get(f"/api/posts/{p['id']}/comments").json()["comments"].__len__() == 3
    assert client.post(f"/api/posts/{p['id']}/comments", headers=bob, json={"body": "x", "parent_id": 99999}).status_code == 404


def test_no_self_notifications_and_no_xp_for_commenting_on_own_post(client, alice):
    p = mk_post(client, alice)
    xp = stats(client, alice)["xp"]
    client.post(f"/api/posts/{p['id']}/comments", headers=alice, json={"body": "Talking to myself"})
    assert client.get("/api/notifications", headers=alice).json()["notifications"] == []
    assert stats(client, alice)["xp"] == xp


def test_comment_delete_permissions(client, alice, bob):
    p = mk_post(client, alice)
    c = client.post(f"/api/posts/{p['id']}/comments", headers=bob, json={"body": "Mine"}).json()
    assert client.delete(f"/api/comments/{c['id']}", headers=alice).status_code == 403
    assert client.delete(f"/api/comments/{c['id']}", headers=bob).status_code == 204
    listed = client.get(f"/api/posts/{p['id']}/comments").json()["comments"]
    assert listed[0]["body"] == "[removed]"


# ---- upvotes, XP, reputation -----------------------------------------------------------------------
def test_upvote_toggle_xp_reputation_notification(client, alice, bob):
    p = mk_post(client, alice)
    xp0, rep0 = stats(client, alice)["xp"], stats(client, alice)["reputation"]
    r = client.post(f"/api/posts/{p['id']}/upvote", headers=bob).json()
    assert r == {"upvoted": True, "upvotes": 1}
    s = stats(client, alice)
    assert s["xp"] == xp0 + 2 and s["reputation"] == rep0 + 1
    assert [n["kind"] for n in client.get("/api/notifications", headers=alice).json()["notifications"]] == ["upvote"]
    # toggling off removes the points again: no way to farm by repeated toggling
    assert client.post(f"/api/posts/{p['id']}/upvote", headers=bob).json() == {"upvoted": False, "upvotes": 0}
    s = stats(client, alice)
    assert s["xp"] == xp0 and s["reputation"] == rep0
    for _ in range(4):
        client.post(f"/api/posts/{p['id']}/upvote", headers=bob)
        client.post(f"/api/posts/{p['id']}/upvote", headers=bob)
    assert stats(client, alice)["xp"] == xp0 and stats(client, alice)["reputation"] == rep0
    assert len(client.get("/api/notifications", headers=alice).json()["notifications"]) == 1  # no spam either


def test_cannot_upvote_own_content(client, alice):
    p = mk_post(client, alice)
    assert client.post(f"/api/posts/{p['id']}/upvote", headers=alice).status_code == 400
    c = client.post(f"/api/posts/{p['id']}/comments", headers=alice, json={"body": "mine"}).json()
    assert client.post(f"/api/comments/{c['id']}/upvote", headers=alice).status_code == 400


def test_new_accounts_cannot_move_reputation(client, api, alice):
    s = get_settings()
    s.rep_min_voter_age_hours = 24
    try:
        bob = api.register("bob")
        p = mk_post(client, alice)
        client.post(f"/api/posts/{p['id']}/upvote", headers=bob)
        assert stats(client, alice)["reputation"] == 0  # upvote recorded, trust points withheld
        assert client.get(f"/api/posts/{p['id']}").json()["upvotes"] == 1
    finally:
        s.rep_min_voter_age_hours = 0


def test_single_voter_reputation_cap(client, alice, bob):
    for i in range(8):
        p = mk_post(client, alice, title=f"Post number {i}")
        client.post(f"/api/posts/{p['id']}/upvote", headers=bob)
    assert stats(client, alice)["reputation"] == 5  # capped: anti-brigading


def test_old_accounts_vote_normally(client, db, api, alice):
    bob = api.register("bob")
    db.query(User).filter_by(username="bob").update({"created_at": utcnow() - timedelta(days=3)})
    db.commit()
    get_settings().rep_min_voter_age_hours = 24
    try:
        p = mk_post(client, alice)
        client.post(f"/api/posts/{p['id']}/upvote", headers=bob)
        assert stats(client, alice)["reputation"] == 1
    finally:
        get_settings().rep_min_voter_age_hours = 0


def test_trusted_contributor_badge_from_ten_reputation(client, api, alice):
    voters = [api.register(f"voter{i}") for i in range(10)]
    p = mk_post(client, alice)
    for v in voters:
        client.post(f"/api/posts/{p['id']}/upvote", headers=v)
    prof = client.get("/api/me/profile", headers=alice).json()
    assert prof["stats"]["reputation"] == 10
    assert "trusted_contributor" in [b["key"] for b in prof["badges"]]


# ---- XP rules & streaks -----------------------------------------------------------------------------------
def test_post_xp_daily_cap_and_first_post_badge(client, alice):
    for i in range(5):
        mk_post(client, alice, title=f"Daily post number {i}")
    assert stats(client, alice)["xp"] == 30  # only 3 posts per day earn XP
    assert "first_post" in [b["key"] for b in client.get("/api/me/profile", headers=alice).json()["badges"]]


def test_reading_and_bookmarking_never_earn_xp(client, alice, source, db):
    from app.ingestion.service import SyncResult, upsert_message
    from app.ingestion.base import RawMessage
    upsert_message(db, source, RawMessage(1, "Hiring a backend dev", utcnow()), SyncResult("x"))
    db.commit()
    client.get("/api/feed", headers=alice)
    client.get("/api/feed/1", headers=alice)
    client.post("/api/bookmarks", headers=alice, json={"target_type": "item", "target_id": 1})
    assert stats(client, alice)["xp"] == 0


def test_streak_counts_consecutive_contribution_days(client, db, alice):
    uid = db.scalar(select(User.id).where(User.username == "alice"))
    today = utcnow().date()
    for back in (0, 1, 2, 4):  # gap at day 3
        db.add(ActivityDay(user_id=uid, day=today - timedelta(days=back)))
    db.commit()
    assert G.current_streak(db, uid) == 3
    # a streak that ended yesterday is still alive today (you haven't had your chance yet)
    db.query(ActivityDay).filter_by(user_id=uid, day=today).delete()
    db.commit()
    assert G.current_streak(db, uid) == 2
    assert G.current_streak(db, uid, today=today + timedelta(days=3)) == 0


def test_posting_records_activity_day(client, db, alice):
    mk_post(client, alice)
    assert stats(client, alice)["streak_days"] == 1


def test_rules_endpoint_matches_enforced_rules(client):
    rules = client.get("/api/gamification/rules").json()
    by_kind = {r["kind"]: r for r in rules["xp"]["rules"]}
    assert by_kind["post_created"]["points"] == 10 and by_kind["post_created"]["daily_cap"] == 3
    assert "Reading or scrolling" in rules["xp"]["never_rewarded"]
    assert {b["key"] for b in rules["badges"]} >= {"welcome", "first_post", "trusted_contributor"}


# ---- social, blocking, moderation, rate limits ----------------------------------------------------------------
def test_follow_unfollow_counts_and_notification(client, alice, bob):
    assert client.post("/api/users/alice/follow", headers=alice).status_code == 400
    r = client.post("/api/users/alice/follow", headers=bob).json()
    assert r["followers"] == 1
    client.post("/api/users/alice/follow", headers=bob)  # idempotent
    assert client.get("/api/users/alice").json()["followers"] == 1
    assert [u["username"] for u in client.get("/api/users/alice/followers").json()["users"]] == ["bob"]
    assert [n["kind"] for n in client.get("/api/notifications", headers=alice).json()["notifications"]] == ["follow"]
    assert client.get("/api/notifications/unread-count", headers=alice).json()["count"] == 1
    client.post("/api/notifications/read", headers=alice)
    assert client.get("/api/notifications/unread-count", headers=alice).json()["count"] == 0
    assert client.delete("/api/users/alice/follow", headers=bob).json()["followers"] == 0


def test_block_hides_content_both_ways_and_stops_interaction(client, alice, bob):
    p = mk_post(client, alice, title="Alice's visible post")
    assert client.post("/api/users/alice/follow", headers=bob).status_code == 200
    client.post("/api/users/bob/block", headers=alice)
    assert client.get("/api/users/alice/followers", headers=alice).json()["users"] == []  # follow severed
    assert client.get("/api/users/bob", headers=alice).status_code == 404
    assert client.get("/api/users/alice", headers=bob).status_code == 404
    assert client.get(f"/api/posts/{p['id']}", headers=bob).status_code == 404
    assert client.get("/api/posts", headers=bob).json()["posts"] == []
    assert client.post("/api/users/alice/follow", headers=bob).status_code == 403
    assert "bob" not in [u["username"] for u in client.get("/api/users", headers=alice).json()["users"]]
    client.delete("/api/users/bob/block", headers=alice)
    assert client.get(f"/api/posts/{p['id']}", headers=bob).status_code == 200


def test_blocked_user_does_not_notify_blocker(client, alice, bob):
    p = mk_post(client, alice)
    client.post("/api/users/bob/block", headers=alice)
    # bob can no longer see the post at all, so he can't comment; and even a direct notify is suppressed
    assert client.post(f"/api/posts/{p['id']}/comments", headers=bob, json={"body": "hi"}).status_code == 404
    assert client.get("/api/notifications", headers=alice).json()["notifications"] == []


def test_report_flow_auto_hide_and_admin_resolution(client, api, alice, bob, make_admin):
    p = mk_post(client, alice, title="Buy cheap followers now")
    reporters = [bob] + [api.register(f"rep{i}") for i in range(2)]
    assert client.post("/api/reports", headers=alice, json={"target_type": "post", "target_id": p["id"], "reason": "spam"}).status_code == 400
    for h in reporters[:2]:
        assert client.post("/api/reports", headers=h, json={"target_type": "post", "target_id": p["id"], "reason": "spam"}).status_code == 201
    dup = client.post("/api/reports", headers=reporters[0], json={"target_type": "post", "target_id": p["id"], "reason": "spam"}).json()
    assert dup.get("already")  # same person can't stack reports
    assert client.get(f"/api/posts/{p['id']}").status_code == 200  # 2 reports: still visible
    client.post("/api/reports", headers=reporters[2], json={"target_type": "post", "target_id": p["id"], "reason": "scam"})
    assert client.get(f"/api/posts/{p['id']}").status_code == 404  # 3 distinct reporters: hidden pending review
    assert client.get(f"/api/posts/{p['id']}", headers=alice).status_code == 200  # the author can still see it
    # moderation queue is admin-only
    assert client.get("/api/admin/reports", headers=bob).status_code == 403
    make_admin("alice")
    q = client.get("/api/admin/reports", headers=alice).json()["reports"]
    assert len(q) == 3 and q[0]["preview"]["status"] == "hidden"
    client.post(f"/api/admin/reports/{q[0]['id']}/resolve?action=dismiss", headers=alice)
    assert client.get(f"/api/posts/{p['id']}").status_code == 200  # restored
    assert client.get("/api/admin/reports", headers=alice).json()["reports"] == []


def test_admin_remove_takes_content_down(client, alice, bob, make_admin):
    p = mk_post(client, alice)
    client.post("/api/reports", headers=bob, json={"target_type": "post", "target_id": p["id"], "reason": "abuse"})
    make_admin("bob")
    rid = client.get("/api/admin/reports", headers=bob).json()["reports"][0]["id"]
    client.post(f"/api/admin/reports/{rid}/resolve?action=remove", headers=bob)
    assert client.get(f"/api/posts/{p['id']}", headers=alice).status_code == 404


def test_feedback_accepts_anonymous_and_signed_in(client, alice, make_admin):
    assert client.post("/api/feedback", json={"message": "Love the idea!"}).status_code == 201
    assert client.post("/api/feedback", headers=alice, json={"message": "Add dark mode", "contact": "@alice"}).status_code == 201
    assert client.post("/api/feedback", json={"message": ""}).status_code == 422
    make_admin("alice")
    assert len(client.get("/api/admin/feedback", headers=alice).json()["feedback"]) == 2


def test_rate_limits_kick_in(client, alice):
    s = get_settings()
    s.rate_limit_enabled = True
    ratelimit.reset()
    try:
        codes = [client.post("/api/posts", headers=alice, json={
            "type": "discussion", "title": f"Spammy post {i}", "body": "Some body text here"}).status_code for i in range(12)]
        assert codes[:10] == [201] * 10 and codes[10:] == [429, 429]
    finally:
        s.rate_limit_enabled = False
        ratelimit.reset()


def test_notifications_are_private_to_their_owner(client, alice, bob):
    client.post("/api/users/alice/follow", headers=bob)
    assert client.get("/api/notifications", headers=bob).json()["notifications"] == []
    assert client.get("/api/notifications").status_code == 401
