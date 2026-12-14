"""Background ingestion worker:  python -m app.worker

Runs a sync of every enabled source every TELEDEV_SYNC_INTERVAL_MINUTES. Deliberately a plain loop,
not Celery/Redis: one process, easy to reason about. Failures are recorded on each source (visible in
the admin page) and never crash the loop. If Telegram asks us to wait (flood wait), we wait at least that long.
"""
from __future__ import annotations

import logging
import signal
import threading

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.ingestion.runner import sync_all

log = logging.getLogger("teledev.worker")


def run_once(session_factory=SessionLocal, adapters=None) -> float:
    """One sync pass. Returns extra seconds to wait before the next pass (0 if none)."""
    extra = 0.0
    try:
        with session_factory() as db:
            for r in sync_all(db, adapters):
                if r.error:
                    log.warning("sync @%s failed: %s", r.source, r.error)
                else:
                    log.info("sync @%s ok: new=%s updated=%s dupes=%s deleted=%s", r.source, r.created,
                             r.updated, r.duplicates, r.deleted)
                if r.retry_after:
                    extra = max(extra, float(r.retry_after))
    except Exception:  # noqa: BLE001 - the loop must survive anything (DB restart, bug in one source...)
        log.exception("sync pass crashed; will try again next interval")
    return extra


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    interval = max(1, get_settings().sync_interval_minutes) * 60
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    log.info("ingestion worker started; interval=%ss", interval)
    while not stop.is_set():
        extra = run_once()
        stop.wait(interval + extra)
    log.info("ingestion worker stopped")


if __name__ == "__main__":
    main()
