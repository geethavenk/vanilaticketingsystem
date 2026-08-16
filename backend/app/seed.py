"""Seed reference data and demo users for local development.

Run: python -m app.seed

The demo passwords here are deliberately obvious and local-only. Real
environments get their admin created separately with a real password from
the secret manager — never from this file (RULES.md S2).
"""

import os
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Category, Role, Team, User

CATEGORIES = [
    "Order issue",
    "Payment",
    "Delivery / shipping",
    "Returns & refunds",
    "Account",
    "Product question",
    "Other",
]

TEAMS = ["Orders", "Payments", "Logistics", "Returns", "Support"]

DEMO_USERS = [
    ("customer@example.com", "Casey Customer", Role.CUSTOMER, "demo1234", None),
    ("agent@example.com", "Alex Agent", Role.AGENT, "demo1234", "Orders"),
    ("admin@example.com", "Avery Admin", Role.ADMIN, "demo1234", None),
]


def main() -> None:
    if os.getenv("ENVIRONMENT", "local") != "local":
        sys.exit("Refusing to seed demo users outside a local environment.")

    db = SessionLocal()
    try:
        for name in CATEGORIES:
            if not db.scalar(select(Category).where(Category.name == name)):
                db.add(Category(name=name))

        for name in TEAMS:
            if not db.scalar(select(Team).where(Team.name == name)):
                db.add(Team(name=name))
        db.flush()

        for email, name, role, password, team_name in DEMO_USERS:
            if db.scalar(select(User).where(User.email == email)):
                continue
            team = (
                db.scalar(select(Team).where(Team.name == team_name))
                if team_name
                else None
            )
            db.add(
                User(
                    email=email,
                    name=name,
                    role=role,
                    password_hash=hash_password(password),
                    team_id=team.id if team else None,
                )
            )

        db.commit()
        print("Seeded categories, teams, and demo users.")
        for email, _, role, password, _ in DEMO_USERS:
            print(f"  {role:9} {email}  /  {password}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
