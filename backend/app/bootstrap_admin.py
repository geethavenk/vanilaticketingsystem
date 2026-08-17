"""Create the first admin account. Run once, per environment.

    python -m app.bootstrap_admin

Reads ADMIN_EMAIL, ADMIN_NAME and ADMIN_PASSWORD from the environment — in a
deployed environment those come from the cloud's secret manager, injected for
this one command. The password is deliberately NOT a command-line argument:
arguments land in shell history and are visible to anyone who can list
processes on the box.

Refuses to run if an admin already exists, so re-running a deploy job can't
quietly mint extra privileged accounts. To add more staff after this, the
first admin uses PATCH /api/v1/users/{id}/role.

Why this exists: /auth/register always creates a customer (there must be no
path from the public API to a privileged account), and app/seed.py refuses to
run outside local. Without this command a fresh production database has zero
admins, nobody can triage, and every ticket sits at NEW forever.
"""

import os
import sys

from sqlalchemy import func, select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Role, User

MIN_PASSWORD_LENGTH = 12


def main() -> int:
    email = (os.getenv("ADMIN_EMAIL") or "").strip().lower()
    name = (os.getenv("ADMIN_NAME") or "").strip()
    password = os.getenv("ADMIN_PASSWORD") or ""

    missing = [
        var
        for var, value in (
            ("ADMIN_EMAIL", email),
            ("ADMIN_NAME", name),
            ("ADMIN_PASSWORD", password),
        )
        if not value
    ]
    if missing:
        print(f"Missing required environment variable(s): {', '.join(missing)}")
        return 2

    if "@" not in email:
        print("ADMIN_EMAIL does not look like an email address.")
        return 2

    if len(password) < MIN_PASSWORD_LENGTH:
        # Length only — this account can read every customer's tickets, so a
        # short password is the wrong trade even in a hurry.
        print(f"ADMIN_PASSWORD must be at least {MIN_PASSWORD_LENGTH} characters.")
        return 2

    db = SessionLocal()
    try:
        existing_admins = db.scalar(
            select(func.count()).select_from(User).where(User.role == Role.ADMIN)
        )
        if existing_admins:
            print(
                f"Refusing to run: {existing_admins} admin account(s) already exist.\n"
                "Grant further roles with PATCH /api/v1/users/{id}/role instead."
            )
            return 1

        conflict = db.scalar(select(User).where(User.email == email))
        if conflict is not None:
            # Promote rather than fail — otherwise bootstrapping is impossible
            # if this person already signed up as a customer.
            conflict.role = Role.ADMIN
            conflict.password_hash = hash_password(password)
            conflict.name = name or conflict.name
            db.commit()
            print(f"Promoted existing user {email} to admin.")
            return 0

        db.add(
            User(
                email=email,
                name=name,
                role=Role.ADMIN,
                password_hash=hash_password(password),
            )
        )
        db.commit()
        # Never print the password, and never log it (RULES.md S3).
        print(f"Created admin {email}.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
