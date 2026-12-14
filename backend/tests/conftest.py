import os

# Must be set before app modules read settings.
os.environ.update({
    "TELEDEV_ENV": "test",
    "TELEDEV_DATABASE_URL": "sqlite://",
    "TELEDEV_SECRET_KEY": "test-secret-key-not-for-production-use-0123456789",
    "TELEDEV_REP_MIN_VOTER_AGE_HOURS": "0",
    "TELEDEV_RATE_LIMIT_ENABLED": "false",
})

import pytest
from http.cookiejar import DefaultCookiePolicy
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import ratelimit
from app.core.config import get_settings
from app.core.db import get_db, make_engine
from app.main import app
from app.models import Base, Source


TEST_DB_URL = os.environ.get("TELEDEV_TEST_DATABASE_URL")  # set to run the suite against PostgreSQL


@pytest.fixture()
def engine():
    if TEST_DB_URL:
        eng = make_engine(TEST_DB_URL)
        Base.metadata.drop_all(eng)
        Base.metadata.create_all(eng)
        yield eng
        eng.dispose()
        return
    eng = make_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    s = Session()
    yield s
    s.close()


@pytest.fixture()
def client(engine, tmp_path):
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    get_settings().upload_dir = str(tmp_path / "uploads")
    ratelimit.reset()
    # Behave like a browser: always send our own Origin. Cookies are NOT kept by default so that tests
    # authenticate explicitly with bearer headers; tests of the cookie flow call allow_cookies(client).
    with TestClient(app, headers={"Origin": "http://localhost:3000"}) as c:
        c.cookies.jar.set_policy(DefaultCookiePolicy(allowed_domains=[]))
        yield c
    app.dependency_overrides.clear()


class Api:
    """Tiny helper so tests read like user stories."""

    def __init__(self, client: TestClient):
        self.client = client

    def register(self, username: str, **extra) -> dict:
        r = self.client.post("/api/auth/register", json={
            "email": f"{username}@example.com", "username": username, "password": "correct-horse-1", **extra})
        assert r.status_code == 201, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def api(client):
    return Api(client)


@pytest.fixture()
def alice(api):
    return api.register("alice")


@pytest.fixture()
def bob(api):
    return api.register("bob")


@pytest.fixture()
def make_admin(client, engine):
    def _make(username: str):
        from app.models import User
        Session = sessionmaker(bind=engine)
        with Session() as s:
            s.query(User).filter_by(username=username).update({"role": "admin"})
            s.commit()
    return _make


@pytest.fixture()
def source(db):
    s = Source(kind="telegram", handle="demo_channel", title="Demo channel", access_mode="fixture")
    db.add(s)
    db.commit()
    return s


def allow_cookies(client: TestClient) -> TestClient:
    client.cookies.jar.set_policy(DefaultCookiePolicy())
    client.cookies.clear()
    return client
