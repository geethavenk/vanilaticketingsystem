"""Ticket state machine — allowed and rejected transitions (RULES.md T1)."""

import pytest

from app.models import Priority, Status, StatusHistory, Ticket
from app.services.tickets import ALLOWED, InvalidTransition, can_transition, transition
from tests.constants import API

# --- the map itself -----------------------------------------------------


@pytest.mark.parametrize(
    "current,target",
    [
        (Status.NEW, Status.TRIAGED),
        (Status.TRIAGED, Status.ASSIGNED),
        (Status.ASSIGNED, Status.IN_PROGRESS),
        (Status.IN_PROGRESS, Status.RESOLVED),
        (Status.RESOLVED, Status.CLOSED),
        (Status.RESOLVED, Status.REOPENED),
        (Status.CLOSED, Status.REOPENED),
        (Status.REOPENED, Status.IN_PROGRESS),
    ],
)
def test_allowed_transitions(current, target):
    assert can_transition(current, target)


@pytest.mark.parametrize(
    "current,target",
    [
        # Skipping triage entirely.
        (Status.NEW, Status.ASSIGNED),
        (Status.NEW, Status.RESOLVED),
        (Status.NEW, Status.CLOSED),
        # Resolving something nobody has started.
        (Status.ASSIGNED, Status.RESOLVED),
        # Going backwards.
        (Status.RESOLVED, Status.IN_PROGRESS),
        (Status.CLOSED, Status.RESOLVED),
        (Status.TRIAGED, Status.NEW),
        # Nonsense.
        (Status.NEW, Status.NEW),
        (Status.CLOSED, Status.CLOSED),
    ],
)
def test_rejected_transitions(current, target):
    assert not can_transition(current, target)


def test_unknown_status_is_rejected_not_crashed():
    assert not can_transition("NEW", "BANANA")
    assert not can_transition("BANANA", "TRIAGED")


def test_every_status_appears_in_the_map():
    """A new status must be given transitions, not silently stranded."""
    reachable = set(ALLOWED) | {t for targets in ALLOWED.values() for t in targets}
    assert reachable == set(Status)


# --- transition() behaviour ---------------------------------------------


def test_transition_writes_history(db, customer, admin, reference):
    ticket = Ticket(
        subject="x",
        requester_id=customer.id,
        category_id=reference["category"].id,
        status=Status.NEW,
    )
    db.add(ticket)
    db.flush()

    transition(db, ticket, Status.TRIAGED, admin, note="looks like a delivery issue")
    db.commit()

    rows = db.query(StatusHistory).filter_by(ticket_id=ticket.id).all()
    assert len(rows) == 1
    assert rows[0].from_status == Status.NEW
    assert rows[0].to_status == Status.TRIAGED
    assert rows[0].changed_by == admin.id
    assert rows[0].note == "looks like a delivery issue"


def test_invalid_transition_raises_and_leaves_status_untouched(
    db, customer, admin, reference
):
    ticket = Ticket(
        subject="x",
        requester_id=customer.id,
        category_id=reference["category"].id,
        status=Status.NEW,
    )
    db.add(ticket)
    db.flush()

    with pytest.raises(InvalidTransition):
        transition(db, ticket, Status.CLOSED, admin)

    assert ticket.status == Status.NEW
    assert db.query(StatusHistory).filter_by(ticket_id=ticket.id).count() == 0


# --- the full flow, over the API ----------------------------------------


def test_full_lifecycle_new_to_closed(
    client, auth, customer, agent, admin, reference, new_ticket
):
    ticket = new_ticket()
    tid = ticket["id"]
    assert ticket["status"] == Status.NEW
    assert ticket["priority"] is None

    # Admin triages: category, priority, team.
    response = client.patch(
        f"{API}/tickets/{tid}/triage",
        headers=auth(admin),
        json={
            "category_id": reference["category"].id,
            "priority": Priority.HIGH,
            "team_id": reference["team"].id,
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == Status.ASSIGNED
    assert response.json()["priority"] == Priority.HIGH
    assert response.json()["team"]["id"] == reference["team"].id

    # Admin assigns an agent.
    response = client.patch(
        f"{API}/tickets/{tid}/assign",
        headers=auth(admin),
        json={"assignee_id": agent.id},
    )
    assert response.status_code == 200
    assert response.json()["assignee"]["id"] == agent.id

    # Agent works it and resolves it.
    for target in (Status.IN_PROGRESS, Status.RESOLVED):
        response = client.patch(
            f"{API}/tickets/{tid}/status", headers=auth(agent), json={"status": target}
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == target

    # Customer confirms.
    response = client.patch(
        f"{API}/tickets/{tid}/status",
        headers=auth(customer),
        json={"status": Status.CLOSED},
    )
    assert response.status_code == 200
    assert response.json()["status"] == Status.CLOSED

    # The whole journey is in the audit trail.
    history = [h["to_status"] for h in response.json()["history"]]
    assert history == [
        Status.TRIAGED,
        Status.ASSIGNED,
        Status.IN_PROGRESS,
        Status.RESOLVED,
        Status.CLOSED,
    ]


def test_customer_can_reopen_a_resolved_ticket(
    client, auth, customer, agent, admin, reference, new_ticket
):
    tid = new_ticket()["id"]
    client.patch(
        f"{API}/tickets/{tid}/triage",
        headers=auth(admin),
        json={
            "category_id": reference["category"].id,
            "priority": Priority.LOW,
            "team_id": reference["team"].id,
        },
    )
    for target in (Status.IN_PROGRESS, Status.RESOLVED):
        client.patch(
            f"{API}/tickets/{tid}/status", headers=auth(agent), json={"status": target}
        )

    response = client.patch(
        f"{API}/tickets/{tid}/status",
        headers=auth(customer),
        json={"status": Status.REOPENED, "note": "still not fixed"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == Status.REOPENED


def test_api_rejects_illegal_transition_with_409(client, auth, agent, new_ticket):
    """Resolving an untriaged ticket must fail server-side, not just in the UI."""
    tid = new_ticket()["id"]
    response = client.patch(
        f"{API}/tickets/{tid}/status",
        headers=auth(agent),
        json={"status": Status.RESOLVED},
    )
    assert response.status_code == 409


def test_triage_twice_is_rejected(client, auth, admin, reference, new_ticket):
    tid = new_ticket()["id"]
    payload = {
        "category_id": reference["category"].id,
        "priority": Priority.MEDIUM,
        "team_id": reference["team"].id,
    }
    assert (
        client.patch(
            f"{API}/tickets/{tid}/triage", headers=auth(admin), json=payload
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"{API}/tickets/{tid}/triage", headers=auth(admin), json=payload
        ).status_code
        == 409
    )
