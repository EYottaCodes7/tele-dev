"""Chooses the right adapter per source and runs a full sync pass."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.base import SourceAdapter
from app.ingestion.bot_adapter import BotAdapter, sync_bot_sources
from app.ingestion.fixture_adapter import FixtureAdapter
from app.ingestion.service import SyncResult, sync_source
from app.ingestion.telethon_adapter import TelethonAdapter
from app.models import Source


def adapter_for(source: Source) -> SourceAdapter:
    if source.access_mode == "mtproto":
        return TelethonAdapter()
    if source.access_mode == "fixture":
        return FixtureAdapter()
    if source.access_mode == "bot":
        return BotAdapter()
    raise ValueError(f"Unknown access_mode: {source.access_mode}")


def sync_one(db: Session, source: Source, adapters: dict[str, SourceAdapter] | None = None, limit: int = 200) -> SyncResult:
    if source.access_mode == "bot":
        bot = (adapters or {}).get("bot") or BotAdapter()
        res = [r for r in sync_bot_sources(db, bot) if r.source == source.handle]
        return res[0] if res else SyncResult(source=source.handle, error="source not enabled")
    adapter = (adapters or {}).get(source.access_mode) or adapter_for(source)
    return sync_source(db, source, adapter, limit=limit)


def sync_all(db: Session, adapters: dict[str, SourceAdapter] | None = None, limit: int = 200) -> list[SyncResult]:
    results: list[SyncResult] = []
    for s in db.scalars(select(Source).where(Source.enabled.is_(True), Source.access_mode != "bot")):
        results.append(sync_one(db, s, adapters, limit))
    bot = (adapters or {}).get("bot") or BotAdapter()
    results.extend(sync_bot_sources(db, bot))
    return results
