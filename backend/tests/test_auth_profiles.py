import hashlib
import hmac
import io
import time

from app.core.config import get_settings


def test_register_login_and_me(client, api):
    h = api.register("alice")
    me = client.get("/api/auth/me", headers=h).json()
    assert me["username"] == "alice" and me["role"] == "user"
    # login by username and by email, case-insensitive
    for ident in ("alice", "ALICE@example.com"):
        r = client.post("/api/auth/login", json={"identifier": ident, "password": "correct-horse-1"})
        assert r.status_code == 200
    # welcome badge granted on signup
    prof = client.get("/api/me/profile", headers=h).json()
    assert [b["key"] for b in prof["badges"]] == ["welcome"]


def test_register_rejects_duplicates_and_bad_input(client, api):
    api.register("alice")
    dup = client.post("/api/auth/register", json={"email": "other@example.com", "username": "alice",
                                                  "password": "correct-horse-1"})
    assert dup.status_code == 409
    for bad in ({"username": "Al"}, {"username": "admin"}, {"username": "has space"}, {"password": "short"}):
        body = {"email": "x@example.com", "username": "validname", "password": "correct-horse-1", **bad}
        assert client.post("/api/auth/register", json=body).status_code == 422, bad


def test_login_errors_do_not_reveal_which_part_was_wrong(client, api):
    api.register("alice")
    wrong_pw = client.post("/api/auth/login", json={"identifier": "alice", "password": "nope-nope-1"})
    no_user = client.post("/api/auth/login", json={"identifier": "ghost", "password": "nope-nope-1"})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json() == no_user.json()


def test_protected_routes_need_a_valid_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_change_password(client, api, alice):
    r = client.post("/api/auth/change-password", headers=alice,
                    json={"current_password": "wrong-password", "new_password": "brand-new-pass-2"})
    assert r.status_code == 400
    r = client.post("/api/auth/change-password", headers=alice,
                    json={"current_password": "correct-horse-1", "new_password": "brand-new-pass-2"})
    assert r.status_code == 204
    assert client.post("/api/auth/login", json={"identifier": "alice", "password": "brand-new-pass-2"}).status_code == 200
    assert client.post("/api/auth/login", json={"identifier": "alice", "password": "correct-horse-1"}).status_code == 401


def _tg_payload(token: str, **over):
    data = {"id": 4242, "first_name": "Abebe", "username": "abebe_dev", "auth_date": int(time.time()), **over}
    check = "\n".join(f"{k}={data[k]}" for k in sorted(data))
    data["hash"] = hmac.new(hashlib.sha256(token.encode()).digest(), check.encode(), hashlib.sha256).hexdigest()
    return data


def test_telegram_login(client):
    s = get_settings()
    s.telegram_bot_token = "123:TESTTOKEN"
    try:
        payload = _tg_payload("123:TESTTOKEN")
        r = client.post("/api/auth/telegram", json=payload)
        assert r.status_code == 200
        h = {"Authorization": f"Bearer {r.json()['access_token']}"}
        assert client.get("/api/auth/me", headers=h).json()["username"] == "abebe_dev"
        # same Telegram id signs into the same account
        again = client.post("/api/auth/telegram", json=_tg_payload("123:TESTTOKEN")).json()["access_token"]
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {again}"}).json()["username"] == "abebe_dev"
        # tampered payload, wrong token, and stale auth_date are all rejected
        assert client.post("/api/auth/telegram", json={**payload, "first_name": "Evil"}).status_code == 401
        assert client.post("/api/auth/telegram", json=_tg_payload("999:OTHER")).status_code == 401
        old = _tg_payload("123:TESTTOKEN", auth_date=int(time.time()) - 10 * 86400)
        assert client.post("/api/auth/telegram", json=old).status_code == 401
    finally:
        s.telegram_bot_token = None


def test_telegram_login_disabled_without_token(client):
    assert client.post("/api/auth/telegram", json={"id": 1, "auth_date": 1, "hash": "x"}).status_code == 503


# ---- profiles & privacy -------------------------------------------------------------
def test_profile_visibility_levels(client, alice, bob):
    # public by default
    assert client.get("/api/users/alice").status_code == 200
    # members-only: hidden from anonymous (as 404), visible to signed-in users
    client.patch("/api/me/profile", headers=alice, json={"visibility": "members"})
    assert client.get("/api/users/alice").status_code == 404
    assert client.get("/api/users/alice", headers=bob).status_code == 200
    # private: hidden from everyone but the owner
    client.patch("/api/me/profile", headers=alice, json={"visibility": "private"})
    assert client.get("/api/users/alice", headers=bob).status_code == 404
    assert client.get("/api/users/alice", headers=alice).status_code == 200


def test_view_as_others_preview(client, alice):
    client.patch("/api/me/profile", headers=alice, json={
        "visibility": "members", "seeking": "a co-founder", "show_right_now": False})
    own = client.get("/api/users/alice", headers=alice).json()
    assert own["right_now"]["seeking"] == "a co-founder"  # owner sees everything
    as_member = client.get("/api/users/alice?preview=member", headers=alice).json()
    assert as_member["visible"] and "right_now" not in as_member  # hidden by the toggle
    as_public = client.get("/api/users/alice?preview=public", headers=alice).json()
    assert as_public["visible"] is False and "members" in as_public["reason"]


def test_preview_is_owner_only(client, alice, bob):
    assert client.get("/api/users/alice?preview=public", headers=bob).status_code == 403


def test_section_toggles_hide_experience_and_activity(client, alice, bob):
    client.post("/api/me/experience", headers=alice, json={"title": "Backend dev", "company": "Acme"})
    assert client.get("/api/users/alice", headers=bob).json()["experience"]
    client.patch("/api/me/profile", headers=alice, json={"show_experience": False, "show_activity": False})
    pub = client.get("/api/users/alice", headers=bob).json()
    assert "experience" not in pub and "activity" not in pub
    assert client.get("/api/users/alice", headers=alice).json()["experience"]  # owner still sees


def test_profile_never_exposes_email_or_reading_history(client, alice, bob):
    body = client.get("/api/users/alice", headers=bob).text
    assert "alice@example.com" not in body
    assert "reading" not in body.lower()


def test_profile_completion_awards_xp_and_badge_once(client, alice):
    client.patch("/api/me/profile", headers=alice, json={"bio": "I build things.", "headline": "Backend dev"})
    client.put("/api/me/skills", headers=alice, json={"skills": ["Python", "FastAPI", "SQL"], "interests": ["AI"]})
    p = client.get("/api/me/profile", headers=alice).json()
    assert p["stats"]["xp"] == 0  # no evidence yet (needs a project or link)
    client.post("/api/me/links", headers=alice, json={"kind": "github", "url": "https://github.com/alice"})
    p = client.get("/api/me/profile", headers=alice).json()
    assert p["stats"]["xp"] == 20
    assert "profile_complete" in [b["key"] for b in p["badges"]]
    # editing again must not pay twice
    client.patch("/api/me/profile", headers=alice, json={"bio": "Updated bio"})
    assert client.get("/api/me/profile", headers=alice).json()["stats"]["xp"] == 20


def test_links_and_projects_validate_urls(client, alice):
    assert client.post("/api/me/links", headers=alice, json={"kind": "website", "url": "javascript:alert(1)"}).status_code == 422
    assert client.post("/api/me/projects", headers=alice, json={"title": "X", "url": "ftp://nope"}).status_code == 422
    assert client.patch("/api/me/profile", headers=alice, json={"avatar_url": "data:text/html,hi"}).status_code == 422
    ok = client.post("/api/me/projects", headers=alice, json={"title": "Tele Dev", "repo_url": "https://github.com/a/b"})
    assert ok.status_code == 201


def test_users_cannot_edit_each_others_items(client, alice, bob):
    pid = client.post("/api/me/projects", headers=alice, json={"title": "Mine"}).json()["id"]
    assert client.delete(f"/api/me/projects/{pid}", headers=bob).status_code == 404
    assert client.delete(f"/api/me/projects/{pid}", headers=alice).status_code == 204


def test_directory_lists_only_visible_profiles_and_filters_by_skill(client, api, alice, bob):
    client.put("/api/me/skills", headers=alice, json={"skills": ["Python"], "interests": []})
    client.patch("/api/me/profile", headers=bob, json={"visibility": "private"})
    names = [u["username"] for u in client.get("/api/users").json()["users"]]
    assert "alice" in names and "bob" not in names
    assert [u["username"] for u in client.get("/api/users?skill=python").json()["users"]] == ["alice"]
    assert client.get("/api/users?skill=cobol").json()["users"] == []


def test_resume_upload_rules(client, alice, bob):
    pdf = io.BytesIO(b"%PDF-1.4\n%fake but has the right magic bytes\n")
    ok = client.post("/api/me/resume", headers=alice, files={"file": ("cv.pdf", pdf, "application/pdf")})
    assert ok.status_code == 201
    # content is checked, not the file name / declared type
    fake = client.post("/api/me/resume", headers=alice,
                       files={"file": ("cv.pdf", io.BytesIO(b"<html>not a pdf</html>"), "application/pdf")})
    assert fake.status_code == 415
    big = client.post("/api/me/resume", headers=alice,
                      files={"file": ("cv.pdf", io.BytesIO(b"%PDF-" + b"0" * (5 * 1024 * 1024)), "application/pdf")})
    assert big.status_code == 413
    # private by default: owner can download, others and anonymous get the same 404
    assert client.get("/api/users/alice/resume", headers=alice).status_code == 200
    assert client.get("/api/users/alice/resume", headers=bob).status_code == 404
    assert client.get("/api/users/alice/resume").status_code == 404
    # sharing with members is an explicit choice, and still requires sign-in
    client.patch("/api/me/profile", headers=alice, json={"resume_public": True})
    r = client.get("/api/users/alice/resume", headers=bob)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert client.get("/api/users/alice/resume").status_code == 404


def test_account_deletion_anonymises_and_frees_the_email(client, api, alice, bob):
    client.post("/api/posts", headers=alice, json={"type": "discussion", "title": "Hello world", "body": "My first post here"})
    client.post("/api/users/alice/follow", headers=bob)
    assert client.delete("/api/auth/me", headers=alice).status_code == 204
    assert client.get("/api/users/alice").status_code == 404
    assert client.post("/api/auth/login", json={"identifier": "alice", "password": "correct-horse-1"}).status_code == 401
    assert client.get("/api/auth/me", headers=alice).status_code == 401  # old token dies with the account
    posts = client.get("/api/posts").json()["posts"]
    assert posts == []  # content removed, nothing identifying left
    api.register("alice")  # username/email can be reused


def test_privacy_settings_only_visible_to_owner(client, alice, bob):
    own = client.get("/api/me/profile", headers=alice).json()
    assert own["settings"]["visibility"] == "public" and own["settings"]["resume_public"] is False
    assert "settings" not in client.get("/api/users/alice", headers=bob).json()
    assert "settings" not in client.get("/api/users/alice?preview=member", headers=alice).json()
    assert "settings" not in client.get("/api/users/alice").json()


# ---- cookie sessions, CSRF, headers, production config ------------------------------------------
from tests.conftest import allow_cookies


def test_login_sets_httponly_cookie_and_cookie_authenticates(client, api):
    api.register("alice")
    allow_cookies(client)
    r = client.post("/api/auth/login", json={"identifier": "alice", "password": "correct-horse-1"})
    sc = r.headers["set-cookie"].lower()
    assert "teledev_session=" in sc and "httponly" in sc and "samesite=lax" in sc
    assert "secure" not in sc  # dev/test over http
    assert client.get("/api/auth/me").json()["username"] == "alice"  # cookie alone is enough
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401  # cookie cleared


def test_cookie_requests_that_change_data_need_our_origin(client, api):
    api.register("alice")
    allow_cookies(client)
    client.post("/api/auth/login", json={"identifier": "alice", "password": "correct-horse-1"})
    body = {"type": "discussion", "title": "Cookie post title", "body": "Cookie post body text"}
    assert client.post("/api/posts", json=body, headers={"Origin": ""}).status_code == 403        # no Origin
    assert client.post("/api/posts", json=body, headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/posts", json=body, headers={"Origin": "", "Referer": "https://evil.example/x"}).status_code == 403
    assert client.post("/api/posts", json=body, headers={"Origin": "", "Referer": "http://localhost:3000/board"}).status_code == 201
    ok = client.post("/api/posts", json=body)  # default test headers include our own Origin
    assert ok.status_code == 201
    assert client.get("/api/posts").status_code == 200  # reads are never blocked


def test_bearer_clients_are_not_subject_to_origin_checks(client, alice):
    r = client.post("/api/posts", headers=alice, json={"type": "discussion", "title": "Bearer post title", "body": "Bearer post body text"})
    assert r.status_code == 201


def test_security_headers_and_no_store(client):
    r = client.get("/api/feed")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store" and "referrer-policy" in r.headers


def test_public_config_hides_bot_username_without_token(client):
    s = get_settings()
    s.telegram_bot_username, s.telegram_bot_token = "tele_dev_bot", None
    try:
        assert client.get("/api/config").json() == {"telegram_bot_username": None}
        s.telegram_bot_token = "1:T"
        assert client.get("/api/config").json() == {"telegram_bot_username": "tele_dev_bot"}
        assert "1:T" not in client.get("/api/config").text  # the token itself is never exposed
    finally:
        s.telegram_bot_username = s.telegram_bot_token = None


def test_production_refuses_unsafe_configuration():
    import pytest
    from app.core.config import Settings
    good = dict(env="prod", secret_key="x" * 40, database_url="postgresql+psycopg2://u:p@db/x", public_url="https://t.example")
    Settings(**good).assert_safe_for_env()
    for bad in ({"secret_key": "short"}, {"secret_key": "dev-insecure-change-me"},
                {"database_url": "sqlite:///x.db"}, {"public_url": "http://t.example"}):
        with pytest.raises(RuntimeError):
            Settings(**{**good, **bad}).assert_safe_for_env()
    assert Settings(**good).secure_cookies is True and Settings(env="dev").secure_cookies is False


def test_cors_origins_accept_comma_separated_and_json():
    from app.core.config import Settings
    assert Settings(cors_origins="https://a.example, https://b.example").cors_origins == ["https://a.example", "https://b.example"]
    assert Settings(cors_origins='["https://a.example"]').cors_origins == ["https://a.example"]


def test_admin_stats(client, alice, bob, make_admin):
    assert client.get("/api/admin/stats", headers=alice).status_code == 403
    make_admin("alice")
    s = client.get("/api/admin/stats", headers=alice).json()
    assert s["users"] == 2 and s["open_reports"] == 0 and s["sources_with_errors"] == []


def test_session_endpoint_is_200_for_anonymous_and_members(client, alice):
    assert client.get("/api/auth/session").json() == {"user": None}
    me = client.get("/api/auth/session", headers=alice).json()["user"]
    assert me["username"] == "alice" and me["role"] == "user"
    assert client.get("/api/auth/session", headers={"Authorization": "Bearer junk"}).json() == {"user": None}
