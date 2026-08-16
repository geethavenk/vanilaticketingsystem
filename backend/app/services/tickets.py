"""Ticket lifecycle. The only place `Ticket.status` is ever written.

Rules C3/C4: every transition goes through `transition()`, which validates it
against ALLOWED and writes a StatusHistory row in the same transaction.
"""

from sqlalchemy.orm import Session

from app.models import Priority, Status, StatusHistory, Ticket, User

# The transition map is the authority. The UI hiding a button is not
# enforcement (C4) — anything not listed here is rejected server-side.
ALLOWED: dict[Status, set[Status]] = {
    Status.NEW: {Status.TRIAGED},
    Status.TRIAGED: {Status.ASSIGNED},
    Status.ASSIGNED: {Status.IN_PROGRESS},
    Status.IN_PROGRESS: {Status.RESOLVED},
    Status.RESOLVED: {Status.CLOSED, Status.REOPENED},
    Status.CLOSED: {Status.REOPENED},
    Status.REOPENED: {Status.IN_PROGRESS},
}


class InvalidTransition(Exception):
    def __init__(self, current: str, target: str) -> None:
        self.current = current
        self.target = target
        super().__init__(f"cannot move ticket from {current} to {target}")


def can_transition(current: str, target: str) -> bool:
    try:
        return Status(target) in ALLOWED[Status(current)]
    except (KeyError, ValueError):
        return False


def transition(
    db: Session,
    ticket: Ticket,
    target: Status,
    actor: User,
    note: str | None = None,
) -> Ticket:
    """Move a ticket to `target`, recording who did it and when."""
    if not can_transition(ticket.status, target):
        raise InvalidTransition(ticket.status, target)

    db.add(
        StatusHistory(
            ticket_id=ticket.id,
            from_status=ticket.status,
            to_status=target,
            changed_by=actor.id,
            note=note,
        )
    )
    ticket.status = target
    db.flush()
    return ticket


def triage(
    db: Session,
    ticket: Ticket,
    actor: User,
    category_id: int,
    priority: Priority,
    team_id: int,
) -> Ticket:
    """Admin categorises the ticket, labels its priority, and routes it.

    This is the human classification step — nothing here is automated (C1).
    Sets the fields, moves NEW -> TRIAGED -> ASSIGNED so both steps are
    visible in the audit trail rather than collapsed into one.
    """
    ticket.category_id = category_id
    ticket.priority = priority
    ticket.team_id = team_id

    transition(db, ticket, Status.TRIAGED, actor, note=f"priority={priority}")
    transition(db, ticket, Status.ASSIGNED, actor, note="routed to team")
    return ticket


def assign(db: Session, ticket: Ticket, assignee: User) -> Ticket:
    """Give the ticket to a specific agent. Does not change status."""
    ticket.assignee_id = assignee.id
    db.flush()
    return ticket
