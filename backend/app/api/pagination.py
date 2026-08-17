"""Pagination shared by the list endpoints.

The total goes in an `X-Total-Count` header rather than wrapping the body in
an envelope, so the response stays a plain list and clients that ignore
paging still work.
"""

from dataclasses import dataclass

from fastapi import Query, Response
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


@dataclass(frozen=True)
class Page:
    limit: int
    offset: int


def pagination(
    limit: int = Query(
        default=DEFAULT_LIMIT,
        ge=1,
        le=MAX_LIMIT,
        description=f"Rows to return (max {MAX_LIMIT}).",
    ),
    offset: int = Query(default=0, ge=0, description="Rows to skip."),
) -> Page:
    """The cap is enforced here, server-side — a client cannot ask for
    everything by sending a huge limit (`ge`/`le` reject it with a 422)."""
    return Page(limit=limit, offset=offset)


def paginate(db: Session, query: Select, page: Page, response: Response) -> list:
    """Run `query` for one page and set X-Total-Count to the full match count."""
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    response.headers["X-Total-Count"] = str(total)
    return list(db.scalars(query.limit(page.limit).offset(page.offset)))
