"""MTProto adapter (Telethon). Reads channels the configured *user account* can access.

Scope & compliance notes
- Only reads channels the authorised account can already see (public channels, or ones it joined).
  It never tries to join private channels or bypass restrictions.
- Credentials (api_id/api_hash) come from the environment; the session file stays out of git.
- Large flood waits are surfaced as RetryableSourceError instead of sleeping for hours.
- NOT yet verified against live Telegram in this repo: see docs/telegram-setup.md for the check.
"""
from __future__ import annotations

import asyncio
from datetime import timezone
from types import SimpleNamespace

from app.core.config import get_settings
from app.ingestion.base import RawMessage, RetryableSourceError, SourceAdapter, SourceUnavailable


def message_to_raw(m, username: str | None) -> RawMessage | None:
    """Map a Telethon Message to our neutral shape. Pure function: unit-testable offline."""
    text = getattr(m, "message", None)
    if text is None and not getattr(m, "media", None):
        return None  # service message
    published = m.date.astimezone(timezone.utc) if m.date.tzinfo else m.date.replace(tzinfo=timezone.utc)
    edited = getattr(m, "edit_date", None)
    if edited is not None:
        edited = edited.astimezone(timezone.utc) if edited.tzinfo else edited.replace(tzinfo=timezone.utc)
    return RawMessage(
        external_id=m.id,
        text=text or "",
        published_at=published,
        url=f"https://t.me/{username}/{m.id}" if username else None,
        edited_at=edited,
        has_media=bool(getattr(m, "media", None)),
    )


class TelethonAdapter(SourceAdapter):
    name = "mtproto"

    def __init__(self, api_id: int | None = None, api_hash: str | None = None, session_path: str | None = None):
        s = get_settings()
        self.api_id = api_id or s.telegram_api_id
        self.api_hash = api_hash or s.telegram_api_hash
        self.session_path = session_path or s.telegram_session_path

    # -- plumbing --------------------------------------------------------------------
    def _run(self, coro_fn):
        if not (self.api_id and self.api_hash):
            raise SourceUnavailable("Telegram API credentials are not configured "
                                    "(TELEDEV_TELEGRAM_API_ID / TELEDEV_TELEGRAM_API_HASH)")
        return asyncio.run(self._with_client(coro_fn))

    async def _with_client(self, coro_fn):
        from telethon import TelegramClient, errors

        client = TelegramClient(self.session_path, self.api_id, self.api_hash)
        await client.connect()  # connect() never prompts; start() would
        try:
            if not await client.is_user_authorized():
                raise SourceUnavailable("Telethon session is not authorised. "
                                        "Run: python -m app.ingestion.cli login")
            return await coro_fn(client)
        except errors.FloodWaitError as e:
            raise RetryableSourceError(f"Telegram flood wait: {e.seconds}s", retry_after=e.seconds) from e
        except (errors.UsernameNotOccupiedError, errors.UsernameInvalidError, errors.ChannelPrivateError,
                errors.ChannelBannedError) as e:
            raise SourceUnavailable(f"Channel is not accessible: {type(e).__name__}") from e
        except ConnectionError as e:
            raise RetryableSourceError(f"Network error: {e}", retry_after=120) from e
        finally:
            await client.disconnect()

    @staticmethod
    async def _entity(client, handle: str):
        try:
            return await client.get_entity(handle)
        except ValueError as e:  # Telethon raises ValueError for unknown usernames
            raise SourceUnavailable(f"Channel @{handle} not found") from e

    # -- adapter API -----------------------------------------------------------------
    def fetch(self, handle: str, *, since_id: int | None, limit: int) -> list[RawMessage]:
        async def go(client):
            ent = await self._entity(client, handle)
            username = getattr(ent, "username", None)
            out: list[RawMessage] = []
            async for m in client.iter_messages(ent, limit=limit, min_id=since_id or 0):
                raw = message_to_raw(m, username)
                if raw:
                    out.append(raw)
            return out

        return self._run(go)

    def refresh(self, handle: str, ids: list[int]) -> dict[int, RawMessage | None]:
        async def go(client):
            ent = await self._entity(client, handle)
            username = getattr(ent, "username", None)
            result: dict[int, RawMessage | None] = {}
            for i in range(0, len(ids), 100):
                chunk = ids[i:i + 100]
                for mid, m in zip(chunk, await client.get_messages(ent, ids=chunk)):
                    result[mid] = message_to_raw(m, username) if m is not None else None
            return result

        return self._run(go)


def interactive_login() -> None:
    """One-time, human-run: sends a login code to the account's phone."""
    from telethon.sync import TelegramClient

    s = get_settings()
    if not (s.telegram_api_id and s.telegram_api_hash):
        raise SystemExit("Set TELEDEV_TELEGRAM_API_ID and TELEDEV_TELEGRAM_API_HASH first "
                         "(from https://my.telegram.org).")
    import os
    os.makedirs(os.path.dirname(s.telegram_session_path) or ".", exist_ok=True)
    with TelegramClient(s.telegram_session_path, s.telegram_api_id, s.telegram_api_hash) as client:
        me = client.get_me()
        print(f"Authorised as {me.first_name} (id {me.id}). Session saved to {s.telegram_session_path}.session")
