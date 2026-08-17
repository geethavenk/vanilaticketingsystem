"""User administration.

How staff come to exist: the first admin is created once by
`python -m app.bootstrap_admin` (see that module), and from then on an admin
grants roles here. Self-registration always produces a customer — there is no
path from the public API to a privileged account.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.api.pagination import Page, paginate, pagination
from app.db.session import get_db
from app.models import Role, Team, User
from app.schemas import RoleIn, UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserOut])
def list_users(
    response: Response,
    role: Role | None = Query(default=None),
    q: str | None = Query(default=None, description="Match on name or email."),
    page: Page = Depends(pagination),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[User]:
    """Admin-only. Used to find the user to promote."""
    query = select(User).order_by(User.name, User.id)

    if role:
        query = query.where(User.role == role)
    if q:
        pattern = f"%{q.strip()}%"
        query = query.where(User.name.ilike(pattern) | User.email.ilike(pattern))

    return paginate(db, query, page, response)


@router.patch("/{user_id}/role", response_model=UserOut)
def set_role(
    user_id: int,
    payload: RoleIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> User:
    """Grant or revoke staff access.

    One guard, expressed as the invariant that actually matters: there must
    always be at least one admin. Reach zero and nobody can triage anything
    and nobody can grant the role back — the only way out is a database edit.

    Stepping down is otherwise allowed: an admin may demote themselves as long
    as another admin remains.
    """
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")

    if target.role == Role.ADMIN and payload.role != Role.ADMIN:
        admin_count = db.scalar(
            select(func.count()).select_from(User).where(User.role == Role.ADMIN)
        )
        if admin_count <= 1:
            detail = (
                "You are the last admin — promote someone else first."
                if target.id == admin.id
                else "Cannot demote the last admin — promote someone else first."
            )
            raise HTTPException(status_code=400, detail=detail)

    if payload.team_id is not None:
        if db.get(Team, payload.team_id) is None:
            raise HTTPException(status_code=400, detail="Unknown team")
        target.team_id = payload.team_id

    target.role = payload.role
    db.commit()
    db.refresh(target)
    return target
