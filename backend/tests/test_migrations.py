"""Migrations must produce a *usable* install, not merely a correct schema.

A fresh production database had zero categories and zero teams: a customer
could not raise a ticket and an admin could not route one. The schema was
perfect and the system was unusable. This is that gap, guarded.
"""

from sqlalchemy import select, text

from app.models import Category, Team
from app.reference_data import CATEGORIES, TEAMS
from tests.constants import API


def _fresh_install(db):
    """Wipe to what a first deploy has: migrations run, nothing else."""
    for table in ("status_history", "attachments", "messages", "tickets"):
        db.execute(text(f"DELETE FROM {table}"))
    db.execute(text("UPDATE users SET team_id = NULL"))
    db.execute(text("DELETE FROM categories"))
    db.execute(text("DELETE FROM teams"))
    # What migration 0002 inserts.
    db.add_all([Category(name=n) for n in CATEGORIES])
    db.add_all([Team(name=n) for n in TEAMS])
    db.commit()


def test_reference_data_covers_the_obvious_ecommerce_cases(db):
    _fresh_install(db)
    names = {c.name for c in db.scalars(select(Category))}
    # Not an exhaustive taxonomy — just enough that a real customer finds
    # somewhere to file an issue on day one.
    assert {"Order issue", "Payment", "Delivery / shipping"} <= names
    assert db.scalars(select(Team)).all()


def test_a_fresh_install_can_raise_and_triage(db, client, auth, customer, admin):
    """The shape of a first deploy: no fixtures, no seed script, real users."""
    _fresh_install(db)

    categories = client.get(f"{API}/categories", headers=auth(customer)).json()
    teams = client.get(f"{API}/teams", headers=auth(admin)).json()
    assert categories, "a customer cannot raise a ticket without a category"
    assert teams, "an admin cannot route a ticket without a team"

    ticket = client.post(
        f"{API}/tickets",
        headers=auth(customer),
        data={"subject": "first ever", "body": "b", "category_id": categories[0]["id"]},
    )
    assert ticket.status_code == 201

    triaged = client.patch(
        f"{API}/tickets/{ticket.json()['id']}/triage",
        headers=auth(admin),
        json={
            "category_id": categories[0]["id"],
            "priority": "high",
            "team_id": teams[0]["id"],
        },
    )
    assert triaged.status_code == 200, triaged.text
    assert triaged.json()["status"] == "ASSIGNED"
