"""Reads messages from a local JSON file. For development, demos, and tests only.

File format: a JSON list of {"id": int, "text": str, "date": ISO-8601, "edited": ISO|null,
"url": str|null, "media": bool, "deleted": bool}. A message with "deleted": true is returned
as None from refresh(), which lets us exercise the deletion path without Telegram.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from app.ingestion.base import RawMessage, SourceAdapter, SourceUnavailable

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "fixtures")


def _dt(v: str | None):
    if not v:
        return None
    d = datetime.fromisoformat(v.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


class FixtureAdapter(SourceAdapter):
    name = "fixture"

    def __init__(self, directory: str | None = None):
        self.dir = directory or FIXTURE_DIR

    def _load(self, handle: str) -> list[dict]:
        path = os.path.join(self.dir, f"{handle}.json")
        if not os.path.exists(path):
            raise SourceUnavailable(f"Fixture file not found: {path}")
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def _raw(d: dict) -> RawMessage:
        return RawMessage(external_id=d["id"], text=d.get("text", ""), published_at=_dt(d["date"]),
                          url=d.get("url"), edited_at=_dt(d.get("edited")), has_media=bool(d.get("media")))

    def fetch(self, handle, *, since_id, limit):
        rows = [d for d in self._load(handle) if not d.get("deleted") and d["id"] > (since_id or 0)]
        rows.sort(key=lambda d: d["id"], reverse=True)
        return [self._raw(d) for d in rows[:limit]]

    def refresh(self, handle, ids):
        by_id = {d["id"]: d for d in self._load(handle)}
        return {i: (None if (i not in by_id or by_id[i].get("deleted")) else self._raw(by_id[i])) for i in ids}
