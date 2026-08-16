"""API contract tests.

The other suites are organised by concern — lifecycle, authorization,
attachments. This one covers the endpoint surface itself: request shapes,
filters, reference data, and the error responses a client has to handle.
"""

import io

import pytest

from app.models import Priority, Status
from tests.constants import API

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


# --- health / auth ------------------------------------------------------


def test_health_needs_no_auth(client):
    """The container platform probes this before any user exists."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_me_returns_the_signed_in_user_without_the_password_hash(client, auth, customer):
    response = client.get(f"{API}/auth/me", headers=auth(customer))
    assert response.status_code == 200

    body = response.json()
    assert body["email"] == customer.email
    assert body["role"] == "customer"
    assert "password_hash" not in body
    assert "password" not in body


def test_register_rejects_a_duplicate_email(client, customer):
    response = client.post(
        f"{API}/auth/register",
        json={"email": customer.email, "name": "Impostor", "password": "pw12345678"},
    )
    assert response.status_code == 400
    assert "already registered" in response.json()["detail"].lower()


def test_register_rejects_a_malformed_email(client):
    response = client.post(
        f"{API}/auth/register",
        json={"email": "not-an-email", "name": "X", "password": "pw12345678"},
    )
    assert response.status_code == 422


def test_login_for_an_unknown_email_looks_like_a_wrong_password(client, customer):
    """Same status and message either way, so accounts can't be enumerated."""
    unknown = client.post(
        f"{API}/auth/login",
        data={"username": "nobody@example.com", "password": "pw12345678"},
    )
    wrong = client.post(
        f"{API}/auth/login",
        data={"username": customer.email, "password": "wrong-password"},
    )
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json()["detail"] == wrong.json()["detail"]


@pytest.mark.parametrize(
    "token",
    ["not-a-jwt", "", "Bearer", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.wrong-signature"],
)
def test_a_malformed_or_forged_token_is_rejected(client, token):
    response = client.get(f"{API}/tickets", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_a_token_for_a_deleted_user_is_rejected(client, auth, customer, db):
    headers = auth(customer)
    assert client.get(f"{API}/tickets", headers=headers).status_code == 200

    db.delete(customer)
    db.commit()

    assert client.get(f"{API}/tickets", headers=headers).status_code == 401


# --- reference data -----------------------------------------------------


def test_categories_are_listed_alphabetically(client, auth, customer, db):
    from app.models import Category

    db.add_all([Category(name="Zebra"), Category(name="Alpha")])
    db.commit()

    names = [
        c["name"] for c in client.get(f"{API}/categories", headers=auth(customer)).json()
    ]
    assert names == sorted(names)
    assert {"Alpha", "Zebra"} <= set(names)


def test_teams_are_listed_for_any_signed_in_user(client, auth, customer, reference):
    response = client.get(f"{API}/teams", headers=auth(customer))
    assert response.status_code == 200
    assert reference["team"].name in [t["name"] for t in response.json()]


def test_agents_lists_staff_only(client, auth, admin, agent, customer):
    body = client.get(f"{API}/agents", headers=auth(admin)).json()

    emails = {u["email"] for u in body}
    assert agent.email in emails
    assert admin.email in emails
    assert customer.email not in emails


# --- creating tickets ---------------------------------------------------


def test_create_rejects_an_unknown_category(client, auth, customer):
    response = client.post(
        f"{API}/tickets",
        headers=auth(customer),
        data={"subject": "s", "body": "b", "category_id": 99999},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Unknown category"


def test_create_requires_subject_body_and_category(client, auth, customer):
    response = client.post(
        f"{API}/tickets", headers=auth(customer), data={"subject": "only"}
    )
    assert response.status_code == 422


def test_create_returns_the_ticket_with_its_first_message(
    client, auth, customer, reference
):
    response = client.post(
        f"{API}/tickets",
        headers=auth(customer),
        data={
            "subject": "  Padded subject  ",
            "body": "The description.",
            "category_id": reference["category"].id,
        },
    )
    assert response.status_code == 201

    body = response.json()
    assert body["subject"] == "Padded subject"  # trimmed
    assert body["status"] == Status.NEW
    assert body["priority"] is None
    assert body["team"] is None
    assert body["assignee"] is None
    assert body["requester"]["id"] == customer.id
    assert len(body["messages"]) == 1
    assert body["messages"][0]["body"] == "The description."
    assert body["history"] == []


def test_an_overlong_subject_is_truncated_not_rejected(client, auth, customer, reference):
    response = client.post(
        f"{API}/tickets",
        headers=auth(customer),
        data={"subject": "x" * 500, "body": "b", "category_id": reference["category"].id},
    )
    assert response.status_code == 201
    assert len(response.json()["subject"]) == 255


# --- messages (the reply endpoint) --------------------------------------


def test_customer_can_reply_on_their_own_ticket(client, auth, customer, new_ticket):
    tid = new_ticket()["id"]

    response = client.post(
        f"{API}/tickets/{tid}/messages",
        headers=auth(customer),
        data={"body": "Any update?"},
    )
    assert response.status_code == 200

    messages = response.json()["messages"]
    assert len(messages) == 2
    assert messages[-1]["body"] == "Any update?"
    assert messages[-1]["sender"]["id"] == customer.id


def test_agent_can_reply_with_an_attachment(client, auth, agent, new_ticket):
    tid = new_ticket()["id"]

    response = client.post(
        f"{API}/tickets/{tid}/messages",
        headers=auth(agent),
        data={"body": "Replacement shipped, label attached."},
        files={"files": ("label.pdf", io.BytesIO(b"%PDF-1.4"), "application/pdf")},
    )
    assert response.status_code == 200

    last = response.json()["messages"][-1]
    assert last["sender"]["role"] == "agent"
    assert len(last["attachments"]) == 1
    assert last["attachments"][0]["filename"] == "label.pdf"


def test_replying_does_not_change_the_status(client, auth, customer, new_ticket):
    tid = new_ticket()["id"]
    response = client.post(
        f"{API}/tickets/{tid}/messages", headers=auth(customer), data={"body": "ping"}
    )
    assert response.json()["status"] == Status.NEW
    assert response.json()["history"] == []


def test_replying_to_a_missing_ticket_is_404(client, auth, customer):
    response = client.post(
        f"{API}/tickets/99999/messages", headers=auth(customer), data={"body": "hello"}
    )
    assert response.status_code == 404


def test_messages_come_back_in_order(client, auth, customer, agent, new_ticket):
    tid = new_ticket()["id"]
    for text in ("first reply", "second reply", "third reply"):
        client.post(
            f"{API}/tickets/{tid}/messages", headers=auth(agent), data={"body": text}
        )

    bodies = [
        m["body"]
        for m in client.get(f"{API}/tickets/{tid}", headers=auth(customer)).json()[
            "messages"
        ]
    ]
    assert bodies[1:] == ["first reply", "second reply", "third reply"]


# --- listing and filters ------------------------------------------------


def test_untriaged_filter_returns_only_new_tickets(
    client, auth, admin, reference, new_ticket
):
    untriaged_id = new_ticket("still new")["id"]
    triaged_id = new_ticket("will be triaged")["id"]
    client.patch(
        f"{API}/tickets/{triaged_id}/triage",
        headers=auth(admin),
        json={
            "category_id": reference["category"].id,
            "priority": Priority.LOW,
            "team_id": reference["team"].id,
        },
    )

    ids = [
        t["id"]
        for t in client.get(f"{API}/tickets?untriaged=true", headers=auth(admin)).json()
    ]
    assert ids == [untriaged_id]


def test_mine_filter_returns_only_tickets_assigned_to_the_caller(
    client, auth, admin, agent, reference, new_ticket
):
    assigned_id = new_ticket("theirs")["id"]
    new_ticket("nobody's")

    payload = {
        "category_id": reference["category"].id,
        "priority": Priority.MEDIUM,
        "team_id": reference["team"].id,
    }
    client.patch(f"{API}/tickets/{assigned_id}/triage", headers=auth(admin), json=payload)
    client.patch(
        f"{API}/tickets/{assigned_id}/assign",
        headers=auth(admin),
        json={"assignee_id": agent.id},
    )

    ids = [
        t["id"]
        for t in client.get(f"{API}/tickets?mine=true", headers=auth(agent)).json()
    ]
    assert ids == [assigned_id]


def test_status_filter(client, auth, admin, reference, new_ticket):
    new_ticket("stays new")
    triaged_id = new_ticket("gets triaged")["id"]
    client.patch(
        f"{API}/tickets/{triaged_id}/triage",
        headers=auth(admin),
        json={
            "category_id": reference["category"].id,
            "priority": Priority.HIGH,
            "team_id": reference["team"].id,
        },
    )

    ids = [
        t["id"]
        for t in client.get(
            f"{API}/tickets?status={Status.ASSIGNED}", headers=auth(admin)
        ).json()
    ]
    assert ids == [triaged_id]


def test_list_is_newest_updated_first(client, auth, customer, agent, new_ticket):
    first = new_ticket("older")["id"]
    second = new_ticket("newer")["id"]

    # Touching the older ticket should float it to the top.
    client.post(
        f"{API}/tickets/{first}/messages", headers=auth(agent), data={"body": "bump"}
    )

    ids = [t["id"] for t in client.get(f"{API}/tickets", headers=auth(customer)).json()]
    assert ids[0] == first
    assert second in ids


def test_missing_ticket_is_404(client, auth, customer):
    assert client.get(f"{API}/tickets/99999", headers=auth(customer)).status_code == 404


# --- triage / assign validation ----------------------------------------


def test_triage_rejects_an_unknown_category(client, auth, admin, reference, new_ticket):
    tid = new_ticket()["id"]
    response = client.patch(
        f"{API}/tickets/{tid}/triage",
        headers=auth(admin),
        json={
            "category_id": 99999,
            "priority": Priority.LOW,
            "team_id": reference["team"].id,
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Unknown category"


def test_triage_rejects_an_unknown_team(client, auth, admin, reference, new_ticket):
    tid = new_ticket()["id"]
    response = client.patch(
        f"{API}/tickets/{tid}/triage",
        headers=auth(admin),
        json={
            "category_id": reference["category"].id,
            "priority": Priority.LOW,
            "team_id": 99999,
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Unknown team"


def test_triage_rejects_an_invalid_priority(client, auth, admin, reference, new_ticket):
    tid = new_ticket()["id"]
    response = client.patch(
        f"{API}/tickets/{tid}/triage",
        headers=auth(admin),
        json={
            "category_id": reference["category"].id,
            "priority": "catastrophic",
            "team_id": reference["team"].id,
        },
    )
    assert response.status_code == 422


def test_assign_rejects_an_unknown_user(client, auth, admin, new_ticket):
    tid = new_ticket()["id"]
    response = client.patch(
        f"{API}/tickets/{tid}/assign", headers=auth(admin), json={"assignee_id": 99999}
    )
    assert response.status_code == 400


def test_status_rejects_an_unknown_value(client, auth, agent, new_ticket):
    tid = new_ticket()["id"]
    response = client.patch(
        f"{API}/tickets/{tid}/status",
        headers=auth(agent),
        json={"status": "DEFENESTRATED"},
    )
    assert response.status_code == 422
