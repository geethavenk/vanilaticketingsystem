"""Auth dependencies. Every route declares who may call it (RULES.md C5)."""

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_token
from app.db.session import get_db
from app.models import Role, Ticket, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise credentials_error from exc

    user = db.get(User, user_id)
    if user is None:
        raise credentials_error
    return user


def require_staff(user: User = Depends(get_current_user)) -> User:
    """Agent or admin. Used for queues and ticket work."""
    if user.role not in (Role.AGENT, Role.ADMIN):
        raise HTTPException(status_code=403, detail="Staff access required")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Admin only. Triage and assignment."""
    if user.role != Role.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def ticket_or_404(db: Session, ticket_id: int) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


def authorize_ticket_access(ticket: Ticket, user: User) -> None:
    """A customer may only touch their own ticket.

    Returns 404 rather than 403 for someone else's ticket so ticket IDs can't
    be enumerated by watching status codes.
    """
    if user.role in (Role.AGENT, Role.ADMIN):
        return
    if ticket.requester_id != user.id:
        raise HTTPException(status_code=404, detail="Ticket not found")
