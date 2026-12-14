from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import COOKIE_NAME, get_settings
from app.core.db import get_db
from app.routers import admin, auth, feed, moderation, posts, profiles, social

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app() -> FastAPI:
    settings = get_settings()
    settings.assert_safe_for_env()
    prod = settings.env == "prod"
    app = FastAPI(title=settings.app_name, version="0.1.0", docs_url=None if prod else "/docs",
                  openapi_url=None if prod else "/openapi.json", redoc_url=None)

    @app.middleware("http")
    async def security(request: Request, call_next):
        # CSRF: a request that authenticates with the session cookie and changes data must come from our
        # own site. SameSite=Lax already blocks cross-site cookies; this checks Origin as a second layer.
        if (request.method not in ("GET", "HEAD", "OPTIONS") and request.cookies.get(COOKIE_NAME)
                and not request.headers.get("authorization")):
            origin = request.headers.get("origin")
            if not origin and request.headers.get("referer"):
                from urllib.parse import urlsplit
                u = urlsplit(request.headers["referer"])
                origin = f"{u.scheme}://{u.netloc}"
            if origin is None or origin.rstrip("/") not in settings.allowed_origins:
                return JSONResponse({"detail": "Cross-site request blocked"}, status_code=403)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
        allow_methods=["*"], allow_headers=["*"],
    )

    @app.get("/health", tags=["ops"])
    def health(db: Session = Depends(get_db)):
        db.execute(text("SELECT 1"))  # proves the DB connection works, not just the process
        return {"status": "ok", "env": settings.env}

    @app.get("/api/config", tags=["ops"])
    def public_config():
        """Non-secret settings the web app needs at runtime."""
        return {"telegram_bot_username": settings.telegram_bot_username if settings.telegram_bot_token else None}

    for r in (auth.router, profiles.router, feed.router, posts.router, social.router,
              moderation.router, admin.router):
        app.include_router(r, prefix="/api")
    return app


app = create_app()
