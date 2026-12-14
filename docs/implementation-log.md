# Implementation log

## Prototype build (stages 1-6 in one pass, per owner's request for large chunks)
**Done and tested (104 automated backend tests + scripted browser walkthroughs):** accounts (email + verified Telegram login),
profiles with section-level privacy and "view as others see you", skills/projects/experience/links, private PDF CV,
feed with category + Amharic/English search + bookmarks, community posts/comments/upvotes, collaboration board with
open/fulfilled state, follows/blocks, in-app notifications, XP/reputation/badges with caps and anti-gaming rules,
reporting + auto-hide + admin queue, feedback, account deletion, Telegram ingestion (MTProto, Bot API, fixture adapters;
dedup, edits, deletions, failure handling), Alembic migration (round-trip verified), operator CLI.

**Known limitations / not verified**
- Telegram adapters have never run against live Telegram (see docs/telegram-setup.md, step 4).
- Verified on SQLite and PostgreSQL 16 (104 tests, migration round trip).
- Search is substring (`LIKE`), fine for the prototype, not for scale; Amharic matching is exact-substring, no stemming.
- Auth is an httpOnly cookie with a CSRF origin check. No email verification or email password reset (operator CLI `reset-password`).
- Rate limiter is in-memory (single process only). No avatar/banner upload (URL only). Telegram sign-in button is built but untested in a real browser.
- Categorisation keywords (incl. Amharic) need review by a native speaker; admins can fix a category via the API.
- Streaks are computed in UTC days. No email/push notifications, no messaging, squads, or React Native (deferred as agreed).
- UI follows the Livery daily.dev v1 kit (path B: own name, logo and copy; Plus Jakarta Sans and Lucide icons from official packages).
- Docker images and Caddy HTTPS have not been built or run (no daemon in the build environment).

## Launch packaging
Dockerfiles, docker-compose (Postgres, migrate, api, worker, web, Caddy), backup/restore scripts, admin UI, privacy/terms pages. See LAUNCH.md.

## Next step
Deploy with LAUNCH.md, then run the live Telegram probe on the test channel.
