"""Staff administration — how privileged accounts come to exist (B1).

The failure this guards against is twofold: a stranger reaching admin, and an
owner locking themselves out of their own system.
"""

import pytest
from sqlalchemy import select

from app.models import Role, User
from tests.constants import API

# --- listing ------------------------------------------------------------


def test_only_admins_can_list_users(client, auth, customer, agent, admin):
    assert client.get(f"{API}/users").status_code == 401
    assert client.get(f"{API}/users", headers=auth(customer)).status_code == 403
    assert client.get(f"{API}/users", headers=auth(agent)).status_code == 403
    assert client.get(f"{API}/users", headers=auth(admin)).status_code == 200


def test_user_list_never_exposes_password_hashes(client, auth, admin, customer):
    for row in client.get(f"{API}/users", headers=auth(admin)).json():
        assert "password_hash" not in row
        assert "password" not in row


def test_users_can_be_filtered_by_role(client, auth, admin, agent, customer):
    body = client.get(f"{API}/users?role=agent", headers=auth(admin)).json()
    assert {u["email"] for u in body} == {agent.email}


def test_users_can_be_searched(client, auth, admin, customer):
    by_name = client.get(f"{API}/users?q=Casey", headers=auth(admin)).json()
    assert customer.email in {u["email"] for u in by_name}

    by_email = client.get(f"{API}/users?q=customer@", headers=auth(admin)).json()
    assert customer.email in {u["email"] for u in by_email}

    assert client.get(f"{API}/users?q=nobodyxyz", headers=auth(admin)).json() == []


# --- granting roles -----------------------------------------------------


def test_admin_can_promote_a_customer_to_agent(client, auth, admin, customer, db):
    response = client.patch(
        f"{API}/users/{customer.id}/role",
        headers=auth(admin),
        json={"role": "agent"},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "agent"

    db.expire_all()
    assert db.get(User, customer.id).role == Role.AGENT


def test_promotion_can_set_the_team_at_the_same_time(
    client, auth, admin, customer, reference
):
    response = client.patch(
        f"{API}/users/{customer.id}/role",
        headers=auth(admin),
        json={"role": "agent", "team_id": reference["team"].id},
    )
    assert response.status_code == 200
    assert response.json()["team_id"] == reference["team"].id


def test_promotion_rejects_an_unknown_team(client, auth, admin, customer):
    response = client.patch(
        f"{API}/users/{customer.id}/role",
        headers=auth(admin),
        json={"role": "agent", "team_id": 99999},
    )
    assert response.status_code == 400


def test_a_promoted_agent_can_immediately_do_agent_work(
    client, auth, admin, customer, other_customer, reference, new_ticket
):
    """The promotion has to actually take effect, not just change a column."""
    tid = new_ticket()["id"]
    assert client.get(f"{API}/agents", headers=auth(other_customer)).status_code == 403

    client.patch(
        f"{API}/users/{other_customer.id}/role",
        headers=auth(admin),
        json={"role": "agent"},
    )

    # A fresh token reflects the new role; the staff-only endpoint now works.
    assert client.get(f"{API}/agents", headers=auth(other_customer)).status_code == 200
    assert (
        client.get(f"{API}/tickets/{tid}", headers=auth(other_customer)).status_code
        == 200
    )


@pytest.mark.parametrize("actor", ["customer", "agent"])
def test_non_admins_cannot_grant_roles(client, auth, request, actor, other_customer):
    caller = request.getfixturevalue(actor)
    response = client.patch(
        f"{API}/users/{other_customer.id}/role",
        headers=auth(caller),
        json={"role": "admin"},
    )
    assert response.status_code == 403


def test_a_customer_cannot_promote_themselves(client, auth, customer):
    response = client.patch(
        f"{API}/users/{customer.id}/role",
        headers=auth(customer),
        json={"role": "admin"},
    )
    assert response.status_code == 403


def test_unknown_user_is_404(client, auth, admin):
    response = client.patch(
        f"{API}/users/99999/role", headers=auth(admin), json={"role": "agent"}
    )
    assert response.status_code == 404


def test_an_invalid_role_is_rejected(client, auth, admin, customer):
    response = client.patch(
        f"{API}/users/{customer.id}/role",
        headers=auth(admin),
        json={"role": "superuser"},
    )
    assert response.status_code == 422


# --- lockout guards -----------------------------------------------------


def test_the_last_admin_cannot_step_down(client, auth, admin):
    """The invariant is >= 1 admin. Reaching zero is unrecoverable without a
    database edit, so it is refused even when the caller asks for it."""
    response = client.patch(
        f"{API}/users/{admin.id}/role", headers=auth(admin), json={"role": "customer"}
    )
    assert response.status_code == 400
    assert "last admin" in response.json()["detail"]


def test_an_admin_may_step_down_once_another_admin_exists(
    client, auth, admin, customer, db
):
    """Stepping down is legitimate — it is only reaching zero that is not."""
    client.patch(
        f"{API}/users/{customer.id}/role", headers=auth(admin), json={"role": "admin"}
    )

    response = client.patch(
        f"{API}/users/{admin.id}/role", headers=auth(admin), json={"role": "customer"}
    )
    assert response.status_code == 200
    assert response.json()["role"] == "customer"

    db.expire_all()
    remaining = db.scalars(select(User).where(User.role == Role.ADMIN)).all()
    assert [u.id for u in remaining] == [customer.id]


def test_the_last_admin_cannot_be_demoted_by_another_admin(
    client, auth, admin, customer, db
):
    """Two admins, one steps down, the survivor cannot then be demoted."""
    client.patch(
        f"{API}/users/{customer.id}/role", headers=auth(admin), json={"role": "admin"}
    )
    assert (
        client.patch(
            f"{API}/users/{admin.id}/role",
            headers=auth(customer),
            json={"role": "customer"},
        ).status_code
        == 200
    )

    # One admin left; demoting them would leave zero.
    response = client.patch(
        f"{API}/users/{customer.id}/role",
        headers=auth(customer),
        json={"role": "customer"},
    )
    assert response.status_code == 400
    assert "last admin" in response.json()["detail"]

    db.expire_all()
    assert len(db.scalars(select(User).where(User.role == Role.ADMIN)).all()) == 1


def test_an_admin_keeping_admin_is_not_blocked(client, auth, admin, reference):
    """Setting the same role is a no-op, not a lockout attempt."""
    response = client.patch(
        f"{API}/users/{admin.id}/role",
        headers=auth(admin),
        json={"role": "admin", "team_id": reference["team"].id},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "admin"
