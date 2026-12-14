"""Small in-memory sliding-window rate limiter.

Good enough for a single-process MVP. When we run more than one worker this must move to
a shared store (Redis or the database) -- tracked as a known limitation.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core.config import COOKIE_NAME, get_settings

_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def reset() -> None:
    _hits.clear()


def limit(name: str, max_calls: int, per_seconds: int):
    def dep(request: Request) -> None:
        if not get_settings().rate_limit_enabled:
            return
        ident = request.client.host if request.client else "unknown"
        auth = request.headers.get("authorization") or request.cookies.get(COOKIE_NAME)
        if auth:
            ident = auth[-24:]  # distinct per session without storing it whole
        key = (name, ident)
        now = time.monotonic()
        q = _hits[key]
        while q and now - q[0] > per_seconds:
            q.popleft()
        if len(q) >= max_calls:
            raise HTTPException(429, f"Too many requests. Try again in a moment.")
        q.append(now)

    return dep
