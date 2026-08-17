from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from fastapi.responses import Response as FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    authorize_ticket_access,
    get_current_user,
    require_admin,
    ticket_or_404,
)
from app.api.pagination import Page, paginate, pagination
from app.db.session import get_db
from app.models import (
    Attachment,
    Category,
    Message,
    Role,
    Status,
    Team,
    Ticket,
    User,
    utcnow,
)
from app.schemas import (
    AssignIn,
    StatusIn,
    TicketDetail,
    TicketSummary,
    TriageIn,
)
from app.services import tickets as service
from app.services.attachments import store_uploads
from app.storage.base import get_storage

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post("", response_model=TicketDetail, status_code=201)
def create_ticket(
    subject: str = Form(...),
    body: str = Form(...),
    category_id: int = Form(...),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Raise a ticket. Anyone signed in can do this; it starts at NEW."""
    if db.get(Category, category_id) is None:
        raise HTTPException(status_code=400, detail="Unknown category")

    ticket = Ticket(
        subject=subject.strip()[:255],
        category_id=category_id,
        requester_id=user.id,
        status=Status.NEW,
    )
    db.add(ticket)
    db.flush()

    message = Message(ticket_id=ticket.id, sender_id=user.id, body=body)
    db.add(message)
    db.flush()
    store_uploads(db, message, files)

    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("", response_model=list[TicketSummary])
def list_tickets(
    response: Response,
    status: str | None = Query(default=None),
    untriaged: bool = Query(default=False),
    mine: bool = Query(default=False),
    raised_by_me: bool = Query(default=False),
    page: Page = Depends(pagination),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Ticket]:
    """Customers see only their own tickets; staff see the queue.

    `raised_by_me` gives staff their own customer-side view — an admin's
    "My tickets" page should show tickets they raised, not the whole queue.

    Paginated: `limit`/`offset`, with the total in `X-Total-Count`.
    """
    query = select(Ticket).order_by(Ticket.updated_at.desc(), Ticket.id.desc())

    if user.role == Role.CUSTOMER or raised_by_me:
        query = query.where(Ticket.requester_id == user.id)
    elif untriaged:
        query = query.where(Ticket.status == Status.NEW)
    elif mine:
        query = query.where(Ticket.assignee_id == user.id)

    if status:
        query = query.where(Ticket.status == status)
    return paginate(db, query, page, response)


@router.get("/{ticket_id}", response_model=TicketDetail)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    ticket = ticket_or_404(db, ticket_id)
    authorize_ticket_access(ticket, user)
    return ticket


@router.post("/{ticket_id}/messages", response_model=TicketDetail)
def add_message(
    ticket_id: int,
    body: str = Form(...),
    files: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Reply on the thread. Same shape for the customer and the agent."""
    ticket = ticket_or_404(db, ticket_id)
    authorize_ticket_access(ticket, user)

    message = Message(ticket_id=ticket.id, sender_id=user.id, body=body)
    db.add(message)
    db.flush()
    store_uploads(db, message, files)

    # A reply is activity: bump the ticket so it surfaces in queues ordered by
    # last update. `onupdate` won't fire here — the ticket row itself is
    # otherwise unchanged.
    ticket.updated_at = utcnow()

    db.commit()
    db.refresh(ticket)
    return ticket


@router.patch("/{ticket_id}/triage", response_model=TicketDetail)
def triage_ticket(
    ticket_id: int,
    payload: TriageIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> Ticket:
    """The human classification step: category, priority, owning team."""
    ticket = ticket_or_404(db, ticket_id)

    if db.get(Category, payload.category_id) is None:
        raise HTTPException(status_code=400, detail="Unknown category")
    if db.get(Team, payload.team_id) is None:
        raise HTTPException(status_code=400, detail="Unknown team")

    try:
        service.triage(
            db, ticket, admin, payload.category_id, payload.priority, payload.team_id
        )
    except service.InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    db.refresh(ticket)
    return ticket


@router.patch("/{ticket_id}/assign", response_model=TicketDetail)
def assign_ticket(
    ticket_id: int,
    payload: AssignIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> Ticket:
    ticket = ticket_or_404(db, ticket_id)

    assignee = db.get(User, payload.assignee_id)
    if assignee is None or assignee.role not in (Role.AGENT, Role.ADMIN):
        raise HTTPException(status_code=400, detail="Assignee must be staff")

    service.assign(db, ticket, assignee)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.patch("/{ticket_id}/status", response_model=TicketDetail)
def change_status(
    ticket_id: int,
    payload: StatusIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Staff drive work forward; the requester closes or reopens."""
    ticket = ticket_or_404(db, ticket_id)
    authorize_ticket_access(ticket, user)

    customer_allowed = {Status.CLOSED, Status.REOPENED}
    if user.role == Role.CUSTOMER and payload.status not in customer_allowed:
        raise HTTPException(
            status_code=403, detail="You can only close or reopen your ticket"
        )

    try:
        service.transition(db, ticket, payload.status, user, note=payload.note)
    except service.InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/{ticket_id}/attachments/{attachment_id}")
def download_attachment(
    ticket_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FileResponse:
    """Served through the API so the same access check applies (C8).

    Attachments are never publicly readable from the bucket.
    """
    ticket = ticket_or_404(db, ticket_id)
    authorize_ticket_access(ticket, user)

    attachment = db.get(Attachment, attachment_id)
    if attachment is None or attachment.message.ticket_id != ticket.id:
        raise HTTPException(status_code=404, detail="Attachment not found")

    data = get_storage().get(attachment.storage_key)
    return FileResponse(
        content=data,
        media_type=attachment.content_type,
        headers={
            # attachment, not inline, so a stored file can't execute in the
            # app's origin if the content type is ever wrong.
            "Content-Disposition": f'attachment; filename="{attachment.filename}"'
        },
    )
