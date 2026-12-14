# Connecting your test Telegram channel

**Status: the Telegram adapters are implemented and unit-tested with mocked responses, but have NOT yet been run
against live Telegram.** Step 4 below is the check that changes that. Don't treat ingestion as proven until it passes.

## Pick an access mode
| Mode | Use when | Limits |
|---|---|---|
| `mtproto` (Telethon) | You can read the channel with your own Telegram account (public channel, or one you joined). Gives history. | Uses a real user account: respect rate limits and Telegram's terms. Never automate joining private channels. |
| `bot` (Bot API) | You admin the channel and can add a bot as an admin. | Only receives *new* posts after the bot is added. No history. Can't see deletions. |
| `fixture` | Development/demo only. | Reads `backend/fixtures/<handle>.json`. |

For a channel you own, `bot` is the simplest and most clearly compliant. `mtproto` is needed for history.

## MTProto steps
1. At https://my.telegram.org -> "API development tools", create an app; note `api_id` and `api_hash`.
2. Put them in `backend/.env` (see `.env.example`). The `secrets/` folder and `*.session` files are git-ignored.
3. One-time login (interactive, sends a code to your Telegram): `cd backend && python -m app.cli login`
4. **Feasibility probe (read-only, writes nothing to the database):** `python -m app.cli probe @your_channel --limit 5`
   - Expect: `OK: read 5 message(s)` with ids, timestamps and `https://t.me/...` links.
   - `NOT ACCESSIBLE` means the account can't read that channel; fix access, don't work around it.
5. Register and sync: `python -m app.cli add-source your_channel "My channel" --mode mtproto`, then `python -m app.cli sync`
6. Re-run `sync` and confirm `new=0` (idempotent). Edit a post in Telegram, sync, confirm `updated=1`. Delete one, sync, confirm `deleted=1`.

## Bot API steps
1. Create a bot with @BotFather, set `TELEDEV_TELEGRAM_BOT_TOKEN`.
2. Add the bot to your channel **as an admin**. (The channel must have a public @username for original links.)
3. `python -m app.cli add-source your_channel "My channel" --mode bot`, post something in the channel, then `python -m app.cli sync`.

## Telegram sign-in (optional)
Uses the same bot token. Set the bot's domain with @BotFather (`/setdomain`) and set `TELEDEV_TELEGRAM_BOT_USERNAME`; the button then appears on the sign-in and join pages by itself (it has not been tried in a real browser yet).
The backend verification (`POST /api/auth/telegram`) is implemented and tested.

On a Docker deployment, prefix the commands with `docker compose exec api` (or `docker compose run --rm api` for interactive login), and use the admin page for add-source/sync.
