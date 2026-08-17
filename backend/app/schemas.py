from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr

from app.models import Priority, Role, Status


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- auth ---------------------------------------------------------------


class RegisterIn(BaseModel):
    email: EmailStr
    name: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORMModel):
    id: int
    email: str
    name: str
    role: str
    team_id: int | None = None


# --- reference data -----------------------------------------------------


class NamedOut(ORMModel):
    id: int
    name: str


class RoleIn(BaseModel):
    """Granting staff access. `team_id` is optional and only meaningful for
    agents; omitting it leaves the current team untouched."""

    role: Role
    team_id: int | None = None


# --- tickets ------------------------------------------------------------


class TicketCreate(BaseModel):
    subject: str
    body: str
    category_id: int


class AttachmentOut(ORMModel):
    id: int
    filename: str
    content_type: str
    size_bytes: int


class MessageOut(ORMModel):
    id: int
    body: str
    created_at: datetime
    sender: UserOut
    attachments: list[AttachmentOut] = []


class HistoryOut(ORMModel):
    id: int
    from_status: str | None
    to_status: str
    changed_at: datetime
    note: str | None = None
    actor: UserOut


class TicketSummary(ORMModel):
    id: int
    subject: str
    status: str
    priority: str | None
    created_at: datetime
    updated_at: datetime
    category: NamedOut
    team: NamedOut | None = None
    requester: UserOut
    assignee: UserOut | None = None


class TicketDetail(TicketSummary):
    messages: list[MessageOut] = []
    history: list[HistoryOut] = []


class TriageIn(BaseModel):
    category_id: int
    priority: Priority
    team_id: int


class AssignIn(BaseModel):
    assignee_id: int


class StatusIn(BaseModel):
    status: Status
    note: str | None = None


class MessageIn(BaseModel):
    body: str
