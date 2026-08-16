"""Role and ownership checks (RULES.md T1/C5).

The case that matters most: a customer must not reach another customer's
ticket by guessing an ID.
"""

from app.models import Priority, Role, Status
from tests.constants import API


def test_customer_cannot_read_another_customers_ticket(
    client, auth, other_customer, new_ticket
):
    tid = new_ticket()["id"]
    response = client.get(f"{API}/tickets/{tid}", headers=auth(other_customer))
    # 404 not 403, so IDs can't be enumerated by watching status codes.
    assert response.status_code == 404


def test_customer_cannot_message_another_customers_ticket(
    client, auth, other_customer, new_ticket
):
    tid = new_ticket()["id"]
    response = client.post(
        f"{API}/tickets/{tid}/messages",
        headers=auth(other_customer),
        data={"body": "let me in"},
    )
    assert response.status_code == 404


def test_customer_list_shows_only_their_own_tickets(
    client, auth, customer, other_customer, reference, new_ticket
):
    new_ticket("mine")
    client.post(
        f"{API}/tickets",
        headers=auth(other_customer),
        data={
            "subject": "theirs",
            "body": "b",
            "category_id": reference["category"].id,
        },
    )

    subjects = {
        t["subject"] for t in client.get(f"{API}/tickets", headers=auth(customer)).json()
    }
    assert subjects == {"mine"}


def test_raised_by_me_scopes_staff_to_their_own_tickets(
    client, auth, admin, customer, reference, new_ticket
):
    """An admin's "My tickets" view must not show the whole queue."""
    new_ticket("customer's ticket")
    client.post(
        f"{API}/tickets",
        headers=auth(admin),
        data={
            "subject": "admin's own ticket",
            "body": "b",
            "category_id": reference["category"].id,
        },
    )

    own = client.get(f"{API}/tickets?raised_by_me=true", headers=auth(admin)).json()
    assert {t["subject"] for t in own} == {"admin's own ticket"}

    # Without the flag, staff still see everything.
    everything = client.get(f"{API}/tickets", headers=auth(admin)).json()
    assert len(everything) == 2


def test_raised_by_me_cannot_widen_a_customers_view(
    client, auth, customer, other_customer, reference, new_ticket
):
    """The flag must never let a customer see more than their own."""
    new_ticket("mine")
    client.post(
        f"{API}/tickets",
        headers=auth(other_customer),
        data={"subject": "theirs", "body": "b", "category_id": reference["category"].id},
    )

    for query in (
        "?raised_by_me=true",
        "?raised_by_me=false",
        "?untriaged=true",
        "?mine=true",
    ):
        subjects = {
            t["subject"]
            for t in client.get(f"{API}/tickets{query}", headers=auth(customer)).json()
        }
        assert subjects == {"mine"}, f"leaked with {query}"


def test_customer_cannot_triage(client, auth, customer, reference, new_ticket):
    tid = new_ticket()["id"]
    response = client.patch(
        f"{API}/tickets/{tid}/triage",
        headers=auth(customer),
        json={
            "category_id": reference["category"].id,
            "priority": Priority.URGENT,
            "team_id": reference["team"].id,
        },
    )
    assert response.status_code == 403


def test_agent_cannot_triage_only_admin_can(
    client, auth, agent, admin, reference, new_ticket
):
    tid = new_ticket()["id"]
    payload = {
        "category_id": reference["category"].id,
        "priority": Priority.LOW,
        "team_id": reference["team"].id,
    }
    assert (
        client.patch(
            f"{API}/tickets/{tid}/triage", headers=auth(agent), json=payload
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"{API}/tickets/{tid}/triage", headers=auth(admin), json=payload
        ).status_code
        == 200
    )


def test_customer_cannot_drive_work_statuses(
    client, auth, customer, admin, reference, new_ticket
):
    """A customer may close or reopen — not mark their own ticket resolved."""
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
    response = client.patch(
        f"{API}/tickets/{tid}/status",
        headers=auth(customer),
        json={"status": Status.IN_PROGRESS},
    )
    assert response.status_code == 403


def test_customer_cannot_assign(client, auth, customer, agent, new_ticket):
    tid = new_ticket()["id"]
    response = client.patch(
        f"{API}/tickets/{tid}/assign",
        headers=auth(customer),
        json={"assignee_id": agent.id},
    )
    assert response.status_code == 403


def test_cannot_assign_a_ticket_to_a_customer(
    client, auth, admin, other_customer, new_ticket
):
    tid = new_ticket()["id"]
    response = client.patch(
        f"{API}/tickets/{tid}/assign",
        headers=auth(admin),
        json={"assignee_id": other_customer.id},
    )
    assert response.status_code == 400


def test_staff_can_read_any_ticket(client, auth, agent, new_ticket):
    tid = new_ticket()["id"]
    assert client.get(f"{API}/tickets/{tid}", headers=auth(agent)).status_code == 200


def test_customers_cannot_list_agents(client, auth, customer):
    assert client.get(f"{API}/agents", headers=auth(customer)).status_code == 403


def test_unauthenticated_requests_are_rejected(client, new_ticket):
    tid = new_ticket()["id"]
    assert client.get(f"{API}/tickets").status_code == 401
    assert client.get(f"{API}/tickets/{tid}").status_code == 401
    assert client.get(f"{API}/categories").status_code == 401


def test_registration_cannot_grant_privileged_roles(client, db):
    """Role is never taken from the request body."""
    from sqlalchemy import select

    from app.models import User

    response = client.post(
        f"{API}/auth/register",
        json={
            "email": "sneaky@example.com",
            "name": "Sneaky",
            "password": "pw12345678",
            "role": "admin",
        },
    )
    assert response.status_code == 200
    user = db.scalar(select(User).where(User.email == "sneaky@example.com"))
    assert user.role == Role.CUSTOMER


def test_login_rejects_a_wrong_password(client, customer):
    response = client.post(
        f"{API}/auth/login", data={"username": customer.email, "password": "wrong"}
    )
    assert response.status_code == 401
