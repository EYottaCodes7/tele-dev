import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select

from app.ingestion.base import RawMessage, RetryableSourceError, SourceAdapter, SourceUnavailable
from app.ingestion.bot_adapter import BotAdapter, sync_bot_sources, update_to_raw
from app.ingestion.categorize import categorize
from app.ingestion.fixture_adapter import FixtureAdapter
from app.ingestion.runner import sync_all, sync_one
from app.ingestion.service import make_title, sync_source
from app.ingestion.telethon_adapter import message_to_raw
from app.models import ImportedItem, Source
from app.models.base import utcnow

NOW = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)


class FakeAdapter(SourceAdapter):
    """In-memory stand-in for a channel. Tests mutate .messages to simulate edits/deletions."""
    name = "fake"

    def __init__(self, messages):
        self.messages = {m.external_id: m for m in messages}
        self.fail: Exception | None = None
        self.can_verify = True

    def fetch(self, handle, *, since_id, limit):
        if self.fail:
            raise self.fail
        rows = sorted((m for m in self.messages.values() if m is not None and m.external_id > (since_id or 0)),
                      key=lambda m: m.external_id, reverse=True)  # None = deleted upstream
        return rows[:limit]

    def refresh(self, handle, ids):
        if self.fail:
            raise self.fail
        return {i: self.messages.get(i) for i in ids} if self.can_verify else {}


def msg(i, text, minutes_ago=10, **kw):
    return RawMessage(i, text, utcnow() - timedelta(minutes=minutes_ago), url=f"https://t.me/demo_channel/{i}", **kw)


def items(db):
    return db.scalars(select(ImportedItem).order_by(ImportedItem.external_id)).all()


# ---- categorisation ------------------------------------------------------------------
@pytest.mark.parametrize("text,expected", [
    ("We are hiring a Senior Backend Engineer. Apply now!", "jobs"),
    ("Summer internship at Ethio telecom for CS graduates", "internships"),
    ("Addis Hackathon 2026 registration is open", "hackathons"),
    ("Free Python course on Coursera for beginners", "learning"),
    ("Freelance React developer needed, contract basis", "freelance"),
    ("Join our Flutter meetup this Saturday", "events"),
    ("New LLM released: what machine learning teams should know", "ai-ml"),
    ("How to structure a Django project with Docker", "programming"),
    ("Telebirr announces new fintech partnership", "news"),
    ("የስራ ማስታወቂያ፡ ሶፍትዌር ገንቢ ያስፈልጋል", "jobs"),
    ("ሃካቶን ምዝገባ ተጀምሯል", "hackathons"),
    ("ሰው ሰራሽ አስተውሎት በኢትዮጵያ", "ai-ml"),
    ("ሰው ሰራሽ አስተውሎት ላይ ስልጠና", "learning"),  # a training *about* AI is a learning resource, like "Python course"
])
def test_categorize_rules(text, expected):
    cat, matched = categorize(text)
    assert cat == expected and matched


def test_categorize_falls_back_to_source_default_then_other():
    assert categorize("Good morning everyone", default="news") == ("news", False)
    assert categorize("Good morning everyone") == ("other", False)


def test_opportunity_wins_over_generic_topic():
    # mentions python + backend (programming) but is clearly a job post
    assert categorize("Hiring: Python backend developer, apply now")[0] == "jobs"


def test_make_title():
    assert make_title("Short headline\nBody continues here") == "Short headline — Body continues here"
    assert make_title("**Bold first line that is long enough**\nrest") == "Bold first line that is long enough"
    long = make_title("word " * 60)
    assert len(long) <= 120 and long.endswith("…")


# ---- core sync behaviour -----------------------------------------------------------------------
def test_sync_persists_attribution_and_original_text(db, source):
    text = "Hiring a Python developer\nSalary negotiable. Apply now via the form."
    a = FakeAdapter([msg(10, text)])
    res = sync_source(db, source, a)
    assert (res.fetched, res.created, res.error) == (1, 1, None)
    it = items(db)[0]
    assert it.text == text  # preserved verbatim
    assert it.external_id == 10 and it.source_id == source.id
    assert it.original_url == "https://t.me/demo_channel/10"
    assert it.category == "jobs" and it.status == "active"
    assert source.last_synced_at and source.last_error is None


def test_sync_is_idempotent(db, source):
    a = FakeAdapter([msg(1, "Hiring dev"), msg(2, "Python tutorial for beginners")])
    sync_source(db, source, a)
    again = sync_source(db, source, a)
    assert again.created == 0 and again.updated == 0 and len(items(db)) == 2


def test_sync_only_fetches_newer_messages(db, source):
    a = FakeAdapter([msg(1, "First hiring post")])
    sync_source(db, source, a)
    a.messages[2] = msg(2, "Second hackathon post")
    res = sync_source(db, source, a)
    assert res.fetched == 1 and res.created == 1 and len(items(db)) == 2


def test_unique_constraint_blocks_duplicate_rows_even_if_logic_fails(db, source):
    from sqlalchemy.exc import IntegrityError
    base = dict(source_id=source.id, external_id=5, title="t", text="x", published_at=utcnow(), content_hash="h")
    db.add(ImportedItem(**base))
    db.commit()
    db.add(ImportedItem(**base))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_edits_update_text_title_and_category(db, source):
    a = FakeAdapter([msg(1, "Python tutorial for beginners")])
    sync_source(db, source, a)
    a.messages[1] = msg(1, "Hiring: Python developer, apply now", edited_at=utcnow())
    res = sync_source(db, source, a)
    it = items(db)[0]
    assert res.updated == 1 and it.text.startswith("Hiring") and it.category == "jobs" and it.edited_at


def test_manual_category_survives_edits(db, source):
    a = FakeAdapter([msg(1, "Python tutorial for beginners")])
    sync_source(db, source, a)
    it = items(db)[0]
    it.category, it.category_source = "events", "manual"
    db.commit()
    a.messages[1] = msg(1, "Hiring: Python developer, apply now", edited_at=utcnow())
    sync_source(db, source, a)
    assert items(db)[0].category == "events"


def test_deleted_upstream_messages_are_hidden_not_destroyed(db, source, client):
    a = FakeAdapter([msg(1, "Hiring dev one"), msg(2, "Hiring dev two")])
    sync_source(db, source, a)
    assert len(client.get("/api/feed").json()["items"]) == 2
    a.messages[1] = None  # deleted at the source
    res = sync_source(db, source, a)
    assert res.deleted == 1
    row = db.scalar(select(ImportedItem).where(ImportedItem.external_id == 1))
    db.refresh(row)
    assert row.status == "deleted"  # retained for audit, never shown
    assert [i["title"] for i in client.get("/api/feed").json()["items"]] == ["Hiring dev two"]
    assert client.get(f"/api/feed/{row.id}").status_code == 404


def test_adapter_that_cannot_verify_never_deletes(db, source):
    a = FakeAdapter([msg(1, "Hiring dev one")])
    sync_source(db, source, a)
    a.can_verify = False
    a.messages[1] = None
    sync_source(db, source, a)
    assert items(db)[0].status == "active"  # 'unknown' is not 'deleted'


def test_old_messages_are_not_rechecked(db, source):
    a = FakeAdapter([msg(1, "Old hiring post", minutes_ago=60 * 24 * 30)])
    sync_source(db, source, a)
    a.messages[1] = None
    assert sync_source(db, source, a).deleted == 0  # outside the 7-day refresh window


def test_media_only_posts_are_skipped(db, source):
    a = FakeAdapter([msg(1, "", has_media=True), msg(2, "   \n ", has_media=True), msg(3, "Hiring someone")])
    res = sync_source(db, source, a)
    assert res.skipped == 2 and res.created == 1


def test_cross_posted_content_is_flagged_as_duplicate_and_hidden(db, source, client):
    other = Source(kind="telegram", handle="other_channel", title="Other", access_mode="fixture")
    db.add(other)
    db.commit()
    text = "Hackathon in Addis this weekend! Register now."
    sync_source(db, source, FakeAdapter([msg(1, text)]))
    res = sync_source(db, other, FakeAdapter([msg(77, "  " + text.upper() + "  ")]))  # whitespace/case differences
    assert res.duplicates == 1
    first, second = items(db)
    assert second.duplicate_of_id == first.id and first.duplicate_of_id is None
    feed = client.get("/api/feed").json()["items"]
    assert len(feed) == 1 and feed[0]["source"]["handle"] == "demo_channel"  # original wins


def test_same_text_edit_collision_does_not_flag_self(db, source):
    sync_source(db, source, FakeAdapter([msg(1, "Hiring dev")]))
    assert items(db)[0].duplicate_of_id is None


# ---- failure handling -------------------------------------------------------------------------------
def test_unavailable_source_is_recorded_not_raised(db, source):
    a = FakeAdapter([msg(1, "Hiring dev")])
    sync_source(db, source, a)
    a.fail = SourceUnavailable("Channel is not accessible: ChannelPrivateError")
    res = sync_source(db, source, a)
    assert res.error and "not accessible" in res.error
    assert source.last_error.startswith("unavailable")
    assert len(items(db)) == 1 and items(db)[0].status == "active"  # existing content untouched


def test_flood_wait_is_reported_with_retry_after(db, source):
    a = FakeAdapter([])
    a.fail = RetryableSourceError("Telegram flood wait: 4000s", retry_after=4000)
    res = sync_source(db, source, a)
    assert res.retry_after == 4000 and "retry in 4000s" in source.last_error


def test_recovery_clears_last_error(db, source):
    a = FakeAdapter([msg(1, "Hiring dev")])
    a.fail = SourceUnavailable("down")
    sync_source(db, source, a)
    assert source.last_error
    a.fail = None
    sync_source(db, source, a)
    assert source.last_error is None


def test_missing_credentials_are_a_clear_error_not_a_crash(db):
    from app.ingestion.telethon_adapter import TelethonAdapter
    s = Source(kind="telegram", handle="somechannel", title="X", access_mode="mtproto")
    db.add(s)
    db.commit()
    res = sync_one(db, s, {"mtproto": TelethonAdapter(api_id=None, api_hash=None)})
    assert res.error and "credentials" in res.error


# ---- Telethon mapping (offline) --------------------------------------------------------------------------------
def test_telethon_message_mapping():
    m = SimpleNamespace(id=42, message="Hello", date=datetime(2026, 1, 1, 12, 0), edit_date=None, media=None)
    raw = message_to_raw(m, "mychannel")
    assert raw.external_id == 42 and raw.url == "https://t.me/mychannel/42"
    assert raw.published_at.tzinfo is not None and not raw.has_media
    assert message_to_raw(m, None).url is None  # no username => no public link, never a guessed one
    service = SimpleNamespace(id=1, message=None, date=NOW, edit_date=None, media=None)
    assert message_to_raw(service, "x") is None
    photo = SimpleNamespace(id=2, message="Caption", date=NOW, edit_date=NOW, media=object())
    r = message_to_raw(photo, "x")
    assert r.has_media and r.edited_at == NOW


# ---- Bot API (mocked HTTP) --------------------------------------------------------------------------------------------
def _update(uid, chat_username, mid, text, edited=False):
    key = "edited_channel_post" if edited else "channel_post"
    body = {"message_id": mid, "chat": {"id": -100, "username": chat_username, "type": "channel"},
            "date": int(NOW.timestamp()), "text": text}
    if edited:
        body["edit_date"] = int(NOW.timestamp()) + 60
    return {"update_id": uid, key: body}


def bot_with(updates, status=200, ok=True, capture=None):
    def handler(request: httpx.Request):
        if capture is not None:
            capture.append(dict(request.url.params))
        return httpx.Response(status, json={"ok": ok, "result": updates, "description": "boom"})
    return BotAdapter(token="1:T", client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_bot_update_mapping():
    h, raw = update_to_raw(_update(1, "MyChan", 7, "Hello"))
    assert h == "mychan" and raw.url == "https://t.me/MyChan/7" and raw.text == "Hello"
    assert update_to_raw({"update_id": 2, "message": {"text": "dm"}}) is None  # DMs are ignored
    assert update_to_raw(_update(3, None, 8, "private channel")) is None  # no username => ignored


def test_bot_sync_routes_updates_by_channel_and_advances_offset(db):
    a = Source(kind="telegram", handle="chan_a", title="A", access_mode="bot")
    b = Source(kind="telegram", handle="chan_b", title="B", access_mode="bot")
    db.add_all([a, b])
    db.commit()
    seen = []
    bot = bot_with([_update(100, "chan_a", 1, "Hiring for A"), _update(101, "chan_b", 1, "Hackathon for B"),
                    _update(102, "unrelated", 1, "Not ours")], capture=seen)
    results = {r.source: r for r in sync_bot_sources(db, bot)}
    assert results["chan_a"].created == 1 and results["chan_b"].created == 1
    assert {i.source.handle for i in items(db)} == {"chan_a", "chan_b"}  # unrelated channel dropped
    assert a.bot_update_offset == b.bot_update_offset == 103
    sync_bot_sources(db, bot_with([], capture=seen))
    assert seen[-1]["offset"] == "103"  # next call confirms what we already processed


def test_bot_edits_update_existing_item(db):
    s = Source(kind="telegram", handle="chan_a", title="A", access_mode="bot")
    db.add(s)
    db.commit()
    sync_bot_sources(db, bot_with([_update(1, "chan_a", 5, "Python tutorial")]))
    sync_bot_sources(db, bot_with([_update(2, "chan_a", 5, "Hiring: Python dev, apply now", edited=True)]))
    it = items(db)[0]
    assert len(items(db)) == 1 and it.category == "jobs" and it.edited_at


def test_bot_errors_are_recorded(db):
    s = Source(kind="telegram", handle="chan_a", title="A", access_mode="bot")
    db.add(s)
    db.commit()
    r = sync_bot_sources(db, bot_with([], status=401, ok=False))[0]
    assert "token rejected" in r.error and s.last_error.startswith("unavailable")
    r = sync_bot_sources(db, bot_with([], status=200, ok=False))[0]
    assert r.retry_after == 60
    r = sync_bot_sources(db, BotAdapter(token=None))[0]
    assert "not configured" in r.error


# ---- fixture adapter + feed API ----------------------------------------------------------------------------------------------
def write_fixture(tmp_path, rows):
    (tmp_path / "demo_channel.json").write_text(json.dumps(rows), encoding="utf-8")
    return FixtureAdapter(str(tmp_path))


def test_fixture_adapter_end_to_end_including_amharic(db, source, tmp_path, client):
    ad = write_fixture(tmp_path, [
        {"id": 1, "text": "የስራ ማስታወቂያ፡ ሶፍትዌር ገንቢ", "date": "2026-11-20T08:00:00Z"},
        {"id": 2, "text": "Python meetup this Friday", "date": "2026-11-20T09:00:00Z"},
        {"id": 3, "text": "will be deleted", "date": "2026-11-20T09:30:00Z"},
    ])
    sync_source(db, source, ad)
    feed = client.get("/api/feed").json()["items"]
    assert [i["external_id"] if "external_id" in i else i["title"] for i in feed][0] == "will be deleted"
    amharic = client.get("/api/feed?category=jobs").json()["items"]
    assert len(amharic) == 1 and "ሶፍትዌር" in amharic[0]["title"]  # Ge'ez text round-trips intact
    found = client.get("/api/feed?q=ሶፍትዌር").json()["items"]
    assert len(found) == 1


def test_feed_api_filters_pagination_and_attribution(db, source, client):
    sync_source(db, source, FakeAdapter([msg(i, f"Hiring developer number {i}", minutes_ago=100 - i) for i in range(1, 26)]
                                       + [msg(100, "Free Python course for everyone")]))
    page1 = client.get("/api/feed?limit=10").json()
    assert len(page1["items"]) == 10 and page1["next_page"] == 2
    ids = [i["id"] for i in page1["items"]]
    page2 = client.get("/api/feed?limit=10&page=2").json()
    assert not set(ids) & {i["id"] for i in page2["items"]}  # no overlap between pages
    assert client.get("/api/feed?limit=50&page=2").json()["next_page"] is None
    it = client.get("/api/feed?category=learning").json()["items"][0]
    assert it["source"] == {"id": source.id, "title": "Demo channel", "handle": "demo_channel", "kind": "telegram",
                            "url": "https://t.me/demo_channel"}
    assert it["original_url"] == "https://t.me/demo_channel/100"
    detail = client.get(f"/api/feed/{it['id']}").json()
    assert detail["text"] == "Free Python course for everyone"
    assert client.get("/api/feed?category=bogus").status_code == 422


def test_disabled_source_disappears_from_feed(db, source, client):
    sync_source(db, source, FakeAdapter([msg(1, "Hiring dev")]))
    source.enabled = False
    db.commit()
    assert client.get("/api/feed").json()["items"] == []


def test_bookmarks_and_unavailable_items(db, source, client, alice):
    a = FakeAdapter([msg(1, "Hiring dev one"), msg(2, "Hackathon two")])
    sync_source(db, source, a)
    item_ids = [i["id"] for i in client.get("/api/feed", headers=alice).json()["items"]]
    for iid in item_ids:
        assert client.post("/api/bookmarks", headers=alice, json={"target_type": "item", "target_id": iid}).status_code == 201
    client.post("/api/bookmarks", headers=alice, json={"target_type": "item", "target_id": item_ids[0]})  # idempotent
    saved = client.get("/api/bookmarks", headers=alice).json()["bookmarks"]
    assert len(saved) == 2 and all(b["item"]["bookmarked"] for b in saved)
    assert client.get("/api/feed", headers=alice).json()["items"][0]["bookmarked"] is True
    assert client.get("/api/feed").json()["items"][0]["bookmarked"] is False  # per-viewer
    a.messages[1] = None
    sync_source(db, source, a)
    saved = client.get("/api/bookmarks", headers=alice).json()["bookmarks"]
    assert sum(1 for b in saved if b["item"].get("unavailable")) == 1  # shown as unavailable, not silently dropped
    assert client.post("/api/bookmarks", headers=alice, json={"target_type": "item", "target_id": 9999}).status_code == 404
    client.delete(f"/api/bookmarks/item/{item_ids[1]}", headers=alice)
    assert len(client.get("/api/bookmarks", headers=alice).json()["bookmarks"]) == 1
    assert client.get("/api/bookmarks").status_code == 401


def test_bookmark_a_post(client, alice, bob):
    p = client.post("/api/posts", headers=bob, json={"type": "discussion", "title": "Worth saving", "body": "Some long enough body"}).json()
    client.post("/api/bookmarks", headers=alice, json={"target_type": "post", "target_id": p["id"]})
    saved = client.get("/api/bookmarks", headers=alice).json()["bookmarks"]
    assert saved[0]["type"] == "post" and saved[0]["post"]["viewer"]["bookmarked"]


def test_sync_all_runs_every_enabled_source(db, tmp_path):
    for h in ("one", "two"):
        db.add(Source(kind="telegram", handle=h, title=h, access_mode="fixture", enabled=h == "one"))
    db.commit()
    ad = FakeAdapter([msg(1, "Hiring dev")])
    res = sync_all(db, {"fixture": ad})
    assert [r.source for r in res] == ["one"] and res[0].created == 1


# ---- admin API ------------------------------------------------------------------------------------------------------------------------------------
def test_admin_source_management_and_manual_sync(db, client, alice, bob, make_admin, tmp_path, monkeypatch):
    make_admin("alice")
    assert client.get("/api/admin/sources", headers=bob).status_code == 403
    r = client.post("/api/admin/sources", headers=alice, json={"handle": "@demo_channel", "title": "Demo", "access_mode": "fixture"})
    assert r.status_code == 201 and r.json()["handle"] == "demo_channel"
    assert client.post("/api/admin/sources", headers=alice, json={"handle": "demo_channel", "title": "Dup"}).status_code == 409
    assert client.post("/api/admin/sources", headers=alice, json={"handle": "x", "title": "Bad"}).status_code == 422
    write_fixture(tmp_path, [{"id": 1, "text": "Hiring dev", "date": "2026-11-20T08:00:00Z"}])
    monkeypatch.setattr("app.ingestion.runner.FixtureAdapter", lambda: FixtureAdapter(str(tmp_path)))
    sync = client.post(f"/api/admin/sources/{r.json()['id']}/sync", headers=alice).json()
    assert sync["created"] == 1 and sync["error"] is None
    item = client.get("/api/feed").json()["items"][0]
    assert client.patch(f"/api/admin/items/{item['id']}?category=events", headers=alice).json()["category"] == "events"
    assert client.patch(f"/api/admin/items/{item['id']}?category=nope", headers=alice).status_code == 422
    client.patch(f"/api/admin/sources/{r.json()['id']}", headers=alice, json={"enabled": False})
    assert client.get("/api/feed").json()["items"] == []
    assert client.get("/api/sources").json() == []


def test_meta_endpoint_lists_category_counts(db, source, client):
    sync_source(db, source, FakeAdapter([msg(1, "Hiring dev"), msg(2, "Hiring another dev")]))
    cats = {c["key"]: c["count"] for c in client.get("/api/meta").json()["categories"]}
    assert cats["jobs"] == 2 and cats["events"] == 0


def test_excerpt_does_not_repeat_the_title_but_original_text_is_untouched(db, source, client):
    text = "Hiring: Python developer\nAddis Ababa, hybrid. Apply now."
    sync_source(db, source, FakeAdapter([msg(1, text), msg(2, "Only one line, no body here at all")]))
    by_title = {i["title"]: i for i in client.get("/api/feed").json()["items"]}
    assert by_title["Hiring: Python developer"]["excerpt"] == "Addis Ababa, hybrid. Apply now."
    assert by_title["Only one line, no body here at all"]["excerpt"] == "Only one line, no body here at all"
    detail = client.get(f"/api/feed/{by_title['Hiring: Python developer']['id']}").json()
    assert detail["text"] == text  # full original text is preserved verbatim


# ---- worker ---------------------------------------------------------------------------------------------
def test_worker_pass_syncs_records_errors_and_survives_crashes(engine, caplog):
    from sqlalchemy.orm import sessionmaker
    from app.worker import run_once
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s:
        s.add(Source(kind="telegram", handle="chan_ok", title="OK", access_mode="fixture"))
        s.commit()
    ok = FakeAdapter([msg(1, "Hiring dev")])
    assert run_once(factory, {"fixture": ok}) == 0
    with factory() as s:
        assert s.query(ImportedItem).count() == 1
    ok.fail = RetryableSourceError("flood", retry_after=900)
    assert run_once(factory, {"fixture": ok}) == 900  # waits at least as long as Telegram asked
    ok.fail = SourceUnavailable("gone")
    assert run_once(factory, {"fixture": ok}) == 0  # recorded on the source, loop continues

    def boom():
        raise RuntimeError("db down")
    assert run_once(boom, {"fixture": ok}) == 0  # never raises
    assert "sync pass crashed" in caplog.text
