# Tele Dev

Discovery, identity and collaboration for Ethiopian developers, fed by the Telegram tech community.
FastAPI + PostgreSQL backend, Next.js web app, styled with the Livery daily.dev v1 kit (original logo and copy). **To launch, read `LAUNCH.md`.** Product brief and Telegram setup are in `docs/`.

## Run it locally
```bash
# Backend
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
python -m app.cli seed-demo                # sample users + labelled sample feed (dev only)
uvicorn app.main:app --port 8000

# Frontend (second terminal)
cd frontend && npm install && npm run dev  # http://localhost:3000  (proxies /api to :8000)
```
Demo logins (after `seed-demo`): `selam_dev`, `dawit_codes`, `hana_ml`, `yonas_mobile` - password `demo-password-1`.
Make yourself admin: `python -m app.cli make-admin <username>`.

## Tests
`cd backend && python -m pytest tests -q` (104 tests, offline; no Telegram or network needed). Set `TELEDEV_TEST_DATABASE_URL` to run them on PostgreSQL. API docs at `/docs` in dev.

## Layout
`backend/app/{models,routers,services,ingestion}` - ingestion is isolated behind `SourceAdapter`.
`backend/app/constants.py` - categories, post types and the XP/badge rules (the in-app "How points work" page is generated from it).
`frontend/app` - pages; `frontend/app/globals.css` - design tokens (restyling starts here).

Worker (feed sync loop): `python -m app.worker`. Admin UI: `/admin` (after `make-admin`).
