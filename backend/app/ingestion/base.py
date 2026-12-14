"""Source adapter contract. Everything Telegram-specific lives behind this interface so the
rest of the app (and the tests) never import Telethon or talk to the network."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


class SourceUnavailable(Exception):
    """Channel is private/missing/banned, credentials missing, or session unauthorised.
    Not retryable without a human changing something."""


class RetryableSourceError(Exception):
    """Temporary failure (flood wait, network). Carries a suggested delay."""

    def __init__(self, message: str, retry_after: int = 60):
        super().__init__(message)
        self.retry_after = retry_after


@dataclass(frozen=True)
class RawMessage:
    external_id: int
    text: str
    published_at: datetime  # timezone-aware UTC
    url: str | None = None  # original post link, when the channel is public
    edited_at: datetime | None = None
    has_media: bool = False


class SourceAdapter(ABC):
    name = "base"

    @abstractmethod
    def fetch(self, handle: str, *, since_id: int | None, limit: int) -> list[RawMessage]:
        """Messages newer than `since_id` (or the latest `limit` messages when None)."""

    @abstractmethod
    def refresh(self, handle: str, ids: list[int]) -> dict[int, RawMessage | None]:
        """Re-read specific messages to detect edits and deletions.
        Map id -> current message, or None if it no longer exists. Adapters that cannot
        verify (Bot API) return an empty dict, meaning 'unknown', never 'deleted'."""
