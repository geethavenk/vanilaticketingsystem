"""First-admin bootstrap (B1).

Without this there is no admin in a fresh production database, so nothing can
ever be triaged. It is also a privileged-account factory, so its guards matter
as much as its happy path.
"""

import pytest
from sqlalchemy import select

from app.bootstrap_admin import main
from app.models import Role, User

GOOD_PASSWORD = "a-long-enough-password"


@pytest.fixture
def run(monkeypatch, db):
    """Invoke the command with a given environment, against the test session."""
    monkeypatch.setattr("app.bootstrap_admin.SessionLocal", lambda: db)

    def _run(**env):
        for var in ("ADMIN_EMAIL", "ADMIN_NAME", "ADMIN_PASSWORD"):
            monkeypatch.delenv(var, raising=False)
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        # The command closes the session it is given; keep it usable for
        # assertions afterwards.
        monkeypatch.setattr(db, "close", lambda: None)
        return main()

    return _run


def test_creates_the_first_admin(run, db):
    assert (
        run(
            ADMIN_EMAIL="owner@example.com",
            ADMIN_NAME="The Owner",
            ADMIN_PASSWORD=GOOD_PASSWORD,
        )
        == 0
    )

    user = db.scalar(select(User).where(User.email == "owner@example.com"))
    assert user.role == Role.ADMIN
    assert user.name == "The Owner"


def test_the_created_admin_can_actually_sign_in_and_triage(
    run, db, client, auth, reference, customer
):
    """End-to-end: bootstrap, log in with those credentials, triage a ticket.

    This is the whole point of B1 — a fresh install must be able to move a
    ticket off NEW.
    """
    run(
        ADMIN_EMAIL="owner@example.com",
        ADMIN_NAME="The Owner",
        ADMIN_PASSWORD=GOOD_PASSWORD,
    )
    from tests.constants import API

    token = client.post(
        f"{API}/auth/login",
        data={"username": "owner@example.com", "password": GOOD_PASSWORD},
    )
    assert token.status_code == 200
    headers = {"Authorization": f"Bearer {token.json()['access_token']}"}

    ticket = client.post(
        f"{API}/tickets",
        headers=auth(customer),
        data={
            "subject": "first ticket",
            "body": "b",
            "category_id": reference["category"].id,
        },
    ).json()

    triaged = client.patch(
        f"{API}/tickets/{ticket['id']}/triage",
        headers=headers,
        json={
            "category_id": reference["category"].id,
            "priority": "high",
            "team_id": reference["team"].id,
        },
    )
    assert triaged.status_code == 200
    assert triaged.json()["status"] == "ASSIGNED"


def test_password_is_never_printed(run, capsys):
    run(
        ADMIN_EMAIL="owner@example.com",
        ADMIN_NAME="Owner",
        ADMIN_PASSWORD="super-secret-password",
    )
    output = capsys.readouterr()
    assert "super-secret-password" not in output.out
    assert "super-secret-password" not in output.err


def test_refuses_when_an_admin_already_exists(run, db, admin):
    assert (
        run(
            ADMIN_EMAIL="second@example.com",
            ADMIN_NAME="Second",
            ADMIN_PASSWORD=GOOD_PASSWORD,
        )
        == 1
    )
    assert db.scalar(select(User).where(User.email == "second@example.com")) is None


def test_promotes_an_existing_customer_rather_than_failing(run, db, customer):
    """Bootstrapping must work even if that person already signed up."""
    assert (
        run(
            ADMIN_EMAIL=customer.email,
            ADMIN_NAME="Now An Admin",
            ADMIN_PASSWORD=GOOD_PASSWORD,
        )
        == 0
    )

    db.expire_all()
    assert db.get(User, customer.id).role == Role.ADMIN


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"ADMIN_EMAIL": "a@example.com"},
        {"ADMIN_EMAIL": "a@example.com", "ADMIN_NAME": "A"},
        {"ADMIN_NAME": "A", "ADMIN_PASSWORD": GOOD_PASSWORD},
    ],
)
def test_missing_variables_fail_loudly(run, env, db):
    assert run(**env) == 2
    assert db.scalar(select(User).where(User.role == Role.ADMIN)) is None


def test_a_short_password_is_refused(run, db):
    assert (
        run(ADMIN_EMAIL="owner@example.com", ADMIN_NAME="Owner", ADMIN_PASSWORD="short")
        == 2
    )
    assert db.scalar(select(User).where(User.role == Role.ADMIN)) is None


def test_a_malformed_email_is_refused(run, db):
    assert (
        run(ADMIN_EMAIL="not-an-email", ADMIN_NAME="Owner", ADMIN_PASSWORD=GOOD_PASSWORD)
        == 2
    )
    assert db.scalar(select(User).where(User.role == Role.ADMIN)) is None


def test_email_is_normalised(run, db):
    run(
        ADMIN_EMAIL="  Owner@Example.COM  ",
        ADMIN_NAME="Owner",
        ADMIN_PASSWORD=GOOD_PASSWORD,
    )
    assert db.scalar(select(User).where(User.email == "owner@example.com")) is not None
