"""Operator CLI.   python -m app.cli --help

  probe @channel     READ-ONLY feasibility check: can our Telegram account read this channel?
  login              one-time interactive Telegram login (creates the session file)
  add-source         register a channel as a content source
  sync               pull new messages for enabled sources
  make-admin <user>  grant admin role (there is intentionally no HTTP endpoint for this)
  reset-password <user>  set a new password (prompted; use when a member is locked out)
  seed-demo          load clearly-labelled sample data for local development
"""
from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.ingestion.base import RetryableSourceError, SourceUnavailable
from app.models import Source, User


def cmd_probe(args) -> int:
    from app.ingestion.telethon_adapter import TelethonAdapter
    handle = args.handle.lstrip("@")
    try:
        msgs = TelethonAdapter().fetch(handle, since_id=None, limit=args.limit)
    except SourceUnavailable as e:
        print(f"NOT ACCESSIBLE: {e}")
        return 2
    except RetryableSourceError as e:
        print(f"RATE LIMITED / TRANSIENT: {e} (retry in {e.retry_after}s)")
        return 3
    print(f"OK: read {len(msgs)} message(s) from @{handle}\n")
    for m in sorted(msgs, key=lambda x: x.external_id, reverse=True):
        preview = (m.text or "<media only>").replace("\n", " ")[:90]
        print(f"#{m.external_id:<8} {m.published_at:%Y-%m-%d %H:%M}Z  {m.url or '(no public link)'}\n          {preview}")
    return 0


def cmd_login(_args) -> int:
    from app.ingestion.telethon_adapter import interactive_login
    interactive_login()
    return 0


def cmd_add_source(args) -> int:
    with SessionLocal() as db:
        handle = args.handle.lstrip("@")
        if db.scalar(select(Source).where(Source.kind == "telegram", Source.handle == handle)):
            print("Source already exists")
            return 1
        db.add(Source(kind="telegram", handle=handle, title=args.title, access_mode=args.mode,
                      default_category=args.default_category))
        db.commit()
        print(f"Added @{handle} ({args.mode})")
    return 0


def cmd_sync(args) -> int:
    from app.ingestion.runner import sync_all, sync_one
    with SessionLocal() as db:
        if args.handle:
            src = db.scalar(select(Source).where(Source.handle == args.handle.lstrip("@")))
            if not src:
                print("No such source")
                return 1
            results = [sync_one(db, src, limit=args.limit)]
        else:
            results = sync_all(db, limit=args.limit)
    for r in results:
        status = f"ERROR: {r.error}" if r.error else "ok"
        print(f"@{r.source}: {status} | fetched={r.fetched} new={r.created} updated={r.updated} "
              f"dupes={r.duplicates} deleted={r.deleted} skipped={r.skipped}")
    return 1 if any(r.error for r in results) else 0


def cmd_make_admin(args) -> int:
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.username == args.username.lower()))
        if not u:
            print("No such user")
            return 1
        u.role = "admin"
        db.commit()
        print(f"{u.username} is now an admin")
    return 0


def cmd_reset_password(args) -> int:
    import getpass
    from app.core.security import hash_password
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.username == args.username.lower(), User.is_active.is_(True)))
        if not u:
            print("No such user")
            return 1
        pw = getpass.getpass("New password (min 8 chars): ")
        if len(pw) < 8 or len(pw.encode()) > 72:
            print("Password must be 8-72 bytes")
            return 1
        if getpass.getpass("Repeat: ") != pw:
            print("Passwords do not match")
            return 1
        u.password_hash = hash_password(pw)
        db.commit()
        print(f"Password updated for {u.username}")
    return 0


def cmd_seed(_args) -> int:
    if get_settings().env == "prod":
        print("Refusing to seed demo data in production")
        return 1
    from app.seed import seed_demo
    with SessionLocal() as db:
        print(seed_demo(db))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("probe", help="read-only access check for a channel")
    s.add_argument("handle")
    s.add_argument("--limit", type=int, default=5)
    s.set_defaults(fn=cmd_probe)
    sub.add_parser("login", help="interactive Telegram login").set_defaults(fn=cmd_login)
    s = sub.add_parser("add-source")
    s.add_argument("handle")
    s.add_argument("title")
    s.add_argument("--mode", choices=["mtproto", "bot", "fixture"], default="mtproto")
    s.add_argument("--default-category", default=None)
    s.set_defaults(fn=cmd_add_source)
    s = sub.add_parser("sync")
    s.add_argument("--handle")
    s.add_argument("--limit", type=int, default=200)
    s.set_defaults(fn=cmd_sync)
    s = sub.add_parser("make-admin")
    s.add_argument("username")
    s.set_defaults(fn=cmd_make_admin)
    s = sub.add_parser("reset-password")
    s.add_argument("username")
    s.set_defaults(fn=cmd_reset_password)
    sub.add_parser("seed-demo", help="sample data for development").set_defaults(fn=cmd_seed)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
