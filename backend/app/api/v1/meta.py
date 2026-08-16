from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_staff
from app.db.session import get_db
from app.models import Category, Role, Team, User
from app.schemas import NamedOut, UserOut

router = APIRouter(tags=["reference"])


@router.get("/categories", response_model=list[NamedOut])
def list_categories(
    db: Session = Depends(get_db), _: User = Depends(get_current_user)
) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.name)))


@router.get("/teams", response_model=list[NamedOut])
def list_teams(
    db: Session = Depends(get_db), _: User = Depends(get_current_user)
) -> list[Team]:
    return list(db.scalars(select(Team).order_by(Team.name)))


@router.get("/agents", response_model=list[UserOut])
def list_agents(
    db: Session = Depends(get_db), _: User = Depends(require_staff)
) -> list[User]:
    """Assignable staff. Staff-only — customers never see the agent list."""
    return list(
        db.scalars(
            select(User)
            .where(User.role.in_([Role.AGENT, Role.ADMIN]))
            .order_by(User.name)
        )
    )
