"""Общие фикстуры. API-тесты по умолчанию используют SQLite в памяти;
чтобы прогнать их на PostgreSQL, задайте TEST_DATABASE_URL."""
from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401
from app.db import Base, get_db, make_engine
from app.main import app
from app.seed import seed


@pytest.fixture(scope="session")
def session_factory():
    url = os.getenv("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:")
    engine = make_engine(url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as db:
        seed(db, force=True)
    yield factory
    Base.metadata.drop_all(engine)


@pytest.fixture(scope="session")
def client(session_factory):
    def _get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def auth_headers(client):
    r = client.post("/api/auth/login", json={"username": "chief", "password": "demo123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def filters(client, auth_headers):
    return client.get("/api/meta/filters", headers=auth_headers).json()


def _login(client, username):
    r = client.post("/api/auth/login", json={"username": username, "password": "demo123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def dcs_headers(client):
    return _login(client, "dcs")


def _period(filters, label):
    return next(p["id"] for p in filters["months"] + filters["quarters"] if p["label"] == label)


@pytest.fixture(scope="session")
def oct_id(filters):
    """Эталонный закрытый месяц (сценарии ТЗ)."""
    return _period(filters, "Октябрь 2026")


@pytest.fixture(scope="session")
def q3_id(filters):
    return _period(filters, "III кв. 2026")


@pytest.fixture(scope="session")
def dec_id(filters):
    """Текущий месяц: данные на DEMO_NOW (09.12.2026 14:30)."""
    return _period(filters, "Декабрь 2026")
