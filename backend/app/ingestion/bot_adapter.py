"""Bot API adapter.

How the Bot API behaves (and why this adapter looks the way it does):
- A bot only receives `channel_post` / `edited_channel_post` updates for channels where it was
  ADDED AS AN ADMIN. It cannot read arbitrary public channels and cannot fetch history.
- Updates are consumed with a single global offset per bot, so one fetch must serve every
  bot-fed source. `sync_bot_sources` fetches once and routes by channel username.
- Telegram does not send deletion events to bots: we never mark bot-sourced items deleted.
- NOT yet verified against the live API in this repo (see docs/telegram-setup.md).
"""
from __future__ import annotations

from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ingestion.base import RawMessage, RetryableSourceError, SourceAdapter, SourceUnavailable
from app.ingestion.service import SyncResult, ingest_messages
from app.models import Source
from app.models.base import utcnow

API = "https://api.telegram.org"


def update_to_raw(update: dict) -> tuple[str, RawMessage] | None:
    msg = update.get("channel_post") or update.get("edited_channel_post")
    if not msg:
        return None
    chat = msg.get("chat", {})
    username = chat.get("username")
    if not username:
        return None  # private channel: no public link, and we only mirror public attribution
    text = msg.get("text") or msg.get("caption") or ""
    has_media = any(k in msg for k in ("photo", "video", "document", "animation", "audio"))
    edit = msg.get("edit_date")
    return username.lower(), RawMessage(
        external_id=msg["message_id"],
        text=text,
        published_at=datetime.fromtimestamp(msg["date"], tz=timezone.utc),
        url=f"https://t.me/{username}/{msg['message_id']}",
        edited_at=datetime.fromtimestamp(edit, tz=timezone.utc) if edit else None,
        has_media=has_media,
    )


class BotAdapter(SourceAdapter):
    name = "bot"

    def __init__(self, token: str | None = None, client: httpx.Client | None = None):
        self.token = token or get_settings().telegram_bot_token
        self._client = client

    def fetch_updates(self, offset: int | None) -> tuple[list[tuple[str, RawMessage]], int | None]:
        if not self.token:
            raise SourceUnavailable("TELEDEV_TELEGRAM_BOT_TOKEN is not configured")
        params = {"allowed_updates": '["channel_post","edited_channel_post"]', "timeout": 0, "limit": 100}
        if offset is not None:
            params["offset"] = offset
        try:
            client = self._client or httpx.Client(timeout=20)
            r = client.get(f"{API}/bot{self.token}/getUpdates", params=params)
        except httpx.HTTPError as e:
            raise RetryableSourceError(f"Network error: {e}", retry_after=120) from e
        if r.status_code == 429:
            raise RetryableSourceError("Bot API rate limit", retry_after=int(r.json().get("parameters", {}).get("retry_after", 30)))
        if r.status_code in (401, 404):
            raise SourceUnavailable("Bot token rejected by Telegram")
        data = r.json()
        if not data.get("ok"):
            raise RetryableSourceError(f"Bot API error: {data.get('description')}", retry_after=60)
        updates = data["result"]
        out = [x for u in updates if (x := update_to_raw(u))]
        nxt = max((u["update_id"] for u in updates), default=None)
        return out, (nxt + 1 if nxt is not None else offset)

    # The per-source interface is not meaningful for the Bot API (see module docstring).
    def fetch(self, handle, *, since_id, limit):  # pragma: no cover
        raise NotImplementedError("use sync_bot_sources")

    def refresh(self, handle, ids):
        return {}  # cannot verify edits/deletions -> 'unknown'


def sync_bot_sources(db: Session, adapter: BotAdapter) -> list[SyncResult]:
    sources = db.scalars(select(Source).where(Source.access_mode == "bot", Source.enabled.is_(True))).all()
    if not sources:
        return []
    by_handle = {s.handle.lower(): s for s in sources}
    results = {s.handle.lower(): SyncResult(source=s.handle) for s in sources}
    offset = max((s.bot_update_offset or 0 for s in sources), default=0) or None
    try:
        messages, next_offset = adapter.fetch_updates(offset)
        grouped: dict[str, list[RawMessage]] = {}
        for handle, raw in messages:
            if handle in by_handle:
                grouped.setdefault(handle, []).append(raw)
        for handle, raws in grouped.items():
            ingest_messages(db, by_handle[handle], raws, results[handle])
        for s in sources:
            s.bot_update_offset, s.last_synced_at, s.last_error = next_offset, utcnow(), None
    except SourceUnavailable as e:
        for s in sources:
            s.last_error = f"unavailable: {e}"
            results[s.handle.lower()].error = str(e)
    except RetryableSourceError as e:
        for s in sources:
            s.last_error = f"retry in {e.retry_after}s: {e}"
            results[s.handle.lower()].error, results[s.handle.lower()].retry_after = str(e), e.retry_after
    db.commit()
    return list(results.values())
