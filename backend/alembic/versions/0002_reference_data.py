"""default categories and teams

Reference data, not demo data. Every install needs it: without categories a
customer cannot raise a ticket at all, and without teams an admin cannot
route one — a fresh database would look healthy and be unusable.

It lives in a migration rather than app/seed.py because seed.py also creates
demo users with known passwords and so refuses to run outside local. Those two
things were conflated; they are separated here.

Idempotent, and the downgrade removes only rows nobody has referenced.

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.reference_data import CATEGORIES, TEAMS

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for table, values in (("categories", CATEGORIES), ("teams", TEAMS)):
        for name in values:
            op.execute(
                sa.text(
                    f"INSERT INTO {table} (name) VALUES (:name) "  # noqa: S608 - table names are literals above
                    "ON CONFLICT (name) DO NOTHING"
                ).bindparams(name=name)
            )


def downgrade() -> None:
    # Only remove rows still unused, so a downgrade cannot orphan a ticket.
    op.execute(
        sa.text(
            "DELETE FROM categories WHERE name = ANY(:names) "
            "AND id NOT IN (SELECT category_id FROM tickets)"
        ).bindparams(names=CATEGORIES)
    )
    op.execute(
        sa.text(
            "DELETE FROM teams WHERE name = ANY(:names) "
            "AND id NOT IN (SELECT team_id FROM tickets WHERE team_id IS NOT NULL) "
            "AND id NOT IN (SELECT team_id FROM users WHERE team_id IS NOT NULL)"
        ).bindparams(names=TEAMS)
    )
