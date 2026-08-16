"""Test fixtures.

Tests run against real PostgreSQL (T2) and make no cloud calls (T3) — the
storage adapter is swapped for an in-memory fake.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://ticketing:localdev@localhost:5432/ticketing_test",
)
os.environ.setdefault("STORAGE_BACKEND", "local")

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.base import Base
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Category, Role, Team, User  # noqa: E402
from app.storage.base import Storage  # noqa: E402
from tests.constants import API  # noqa: E402

engine = create_engine(settings.database_url)
TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class FakeStorage(Storage):
    """In-memory stand-in so the suite never touches a cloud."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = data

    def get(self, key: str) -> bytes:
        return self.objects[key]


@pytest.fixture(autouse=True)
def fake_storage(monkeypatch):
    storage = FakeStorage()
    monkeypatch.setattr("app.services.attachments.get_storage", lambda: storage)
    monkeypatch.setattr("app.api.v1.tickets.get_storage", lambda: storage)
    return storage


@pytest.fixture(autouse=True)
def db():
    """Fresh schema per test — no state leaks between tests (T4)."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = TestSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def reference(db):
    category = Category(name="Order issue")
    team = Team(name="Orders")
    db.add_all([category, team])
    db.commit()
    return {"category": category, "team": team}


def _make_user(db, email: str, role: str, name: str = "Test User") -> User:
    user = User(
        email=email, name=name, role=role, password_hash=hash_password("pw12345678")
    )
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def customer(db):
    return _make_user(db, "customer@example.com", Role.CUSTOMER, "Casey")


@pytest.fixture
def other_customer(db):
    return _make_user(db, "other@example.com", Role.CUSTOMER, "Other")


@pytest.fixture
def agent(db):
    return _make_user(db, "agent@example.com", Role.AGENT, "Alex")


@pytest.fixture
def admin(db):
    return _make_user(db, "admin@example.com", Role.ADMIN, "Avery")


@pytest.fixture
def auth(client):
    """Return an Authorization header for a given user."""

    def _auth(user: User) -> dict[str, str]:
        response = client.post(
            f"{API}/auth/login", data={"username": user.email, "password": "pw12345678"}
        )
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _auth


@pytest.fixture
def new_ticket(client, auth, customer, reference):
    """A ticket sitting at NEW, raised by `customer`."""

    def _create(subject: str = "Order never arrived") -> dict:
        response = client.post(
            f"{API}/tickets",
            headers=auth(customer),
            data={
                "subject": subject,
                "body": "It has been three weeks.",
                "category_id": reference["category"].id,
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _create
