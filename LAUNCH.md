# Launching Tele Dev

This takes a fresh Linux server (Ubuntu 22.04+, 2 GB RAM is enough) and a domain name from nothing to a live site.
Nothing here has been run on a real server yet. See "What was and wasn't tested" at the bottom, and use step 6 as your own check.

## 0. You need
- A server with a public IP, with ports 80 and 443 open.
- A domain (or subdomain) whose DNS **A record** points to that IP. Caddy gets the HTTPS certificate automatically, and only once DNS resolves.
- Docker with the Compose plugin: `curl -fsSL https://get.docker.com | sh`

## 1. Get the code onto the server
Unzip the delivery (or `git clone` your repo) and `cd tele-dev`.

## 2. Configure
```bash
cp .env.production.example .env
nano .env
```
Set `DOMAIN` (e.g. `teledev.example.com`, no `https://`), and generate the two secrets and paste them in:
```bash
openssl rand -hex 32   # TELEDEV_SECRET_KEY
openssl rand -hex 24   # POSTGRES_PASSWORD
```
Leave the Telegram lines empty for now. The app refuses to start in production with a short secret or a non-HTTPS domain, by design.

## 3. Start
```bash
docker compose up -d --build
docker compose ps          # db, api, worker, web, caddy should be "running"; migrate exits "0"
curl https://YOUR_DOMAIN/health   # {"status":"ok","env":"prod"}
```
Open `https://YOUR_DOMAIN`. If the build fails, send me the last 30 lines of `docker compose build` output.

## 4. Create your admin account
Register on the site, then promote yourself:
```bash
docker compose exec api python -m app.cli make-admin YOUR_USERNAME
```
The admin icon (shield) appears in the header after you sign in again. Lost a password? `docker compose exec api python -m app.cli reset-password USERNAME`.

## 5. Connect your Telegram channel (optional until you're ready)
Follow `docs/telegram-setup.md`. Short version for a channel you own, using a bot:
1. Create a bot with @BotFather, add it to the channel as admin.
2. Put `TELEDEV_TELEGRAM_BOT_TOKEN` and `TELEDEV_TELEGRAM_BOT_USERNAME` in `.env`, then `docker compose up -d`.
3. In the admin page, add the source (mode `bot`) and press Sync. The worker then re-syncs every few minutes by itself.

For history (mtproto mode) run the one-time interactive login inside the container:
`docker compose run --rm api python -m app.cli login`, then `probe` before trusting it. That path has never been run against live Telegram.

## 6. Check it yourself before you announce it
- [ ] `https://YOUR_DOMAIN/health` returns ok, and the padlock is valid.
- [ ] Register a second test account in a private window; post on the board; comment from the first account.
- [ ] Admin page loads, and a Sync of your channel shows new items in the feed.
- [ ] Settings → privacy: hide a section and use "view as visitor".
- [ ] `docker compose restart` and confirm you stay signed in and the data is still there.

## Backups (do this before inviting people)
```bash
scripts/backup.sh               # writes backups/teledev-<time>.sql.gz, keeps the newest 14
scripts/restore.sh backups/FILE # destroys current data, asks first
```
Schedule it daily: `crontab -e` → `0 3 * * * cd /path/to/tele-dev && scripts/backup.sh`. Copy `backups/` off the server too.
Uploaded CVs live in the `appdata` Docker volume (also back it up if you rely on them).

## Updating later
```bash
git pull   # or replace the files
docker compose up -d --build   # runs migrations automatically
```

## Known limits you should know about
- No email verification and no email-based password reset (use `reset-password` or Telegram sign-in).
- One API process only, because the rate limiter is in memory. That is fine for a first launch; don't scale it horizontally without moving it to Redis.
- The Privacy and Terms pages are plain-language drafts that describe what the code really does. Have them reviewed locally before launch.
- Category keywords (English and Amharic) need review by a native speaker; admins can fix individual categories through the API.

## What was and wasn't tested
Tested: 104 backend tests on SQLite and on PostgreSQL 16; migrations up/down; a browser walkthrough of the redesigned app; the production-mode API (cookies, CSRF, no docs) with the standalone web build against PostgreSQL; the admin flow; `docker compose config` validation.
**Not tested** (no Docker daemon, no Telegram credentials or server in the build environment): building the Docker images, Caddy's HTTPS issuance, live Telegram ingestion, and the Telegram Login button in a real browser.
