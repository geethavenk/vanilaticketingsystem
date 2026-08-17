"""List pagination (B2).

Before this, GET /tickets returned every matching row — fine at demo volume,
a slow query and a multi-megabyte response at real volume.
"""

import pytest

from app.api.pagination import DEFAULT_LIMIT, MAX_LIMIT
from tests.constants import API


@pytest.fixture
def many_tickets(client, auth, customer, reference):
    """Create n tickets, oldest first."""

    def _create(n: int) -> list[int]:
        ids = []
        for i in range(n):
            response = client.post(
                f"{API}/tickets",
                headers=auth(customer),
                data={
                    "subject": f"ticket {i:03d}",
                    "body": "b",
                    "category_id": reference["category"].id,
                },
            )
            ids.append(response.json()["id"])
        return ids

    return _create


def test_total_count_header_reports_the_full_match(client, auth, customer, many_tickets):
    many_tickets(7)
    response = client.get(f"{API}/tickets?limit=3", headers=auth(customer))

    assert len(response.json()) == 3
    assert response.headers["X-Total-Count"] == "7"


def test_offset_walks_the_whole_list_without_gaps_or_repeats(
    client, auth, customer, many_tickets
):
    created = set(many_tickets(10))

    seen = []
    for offset in range(0, 10, 4):
        page = client.get(
            f"{API}/tickets?limit=4&offset={offset}", headers=auth(customer)
        ).json()
        seen.extend(t["id"] for t in page)

    assert len(seen) == len(set(seen)) == 10
    assert set(seen) == created


def test_offset_past_the_end_is_empty_not_an_error(client, auth, customer, many_tickets):
    many_tickets(3)
    response = client.get(f"{API}/tickets?offset=100", headers=auth(customer))
    assert response.status_code == 200
    assert response.json() == []
    assert response.headers["X-Total-Count"] == "3"


def test_a_client_cannot_ask_for_everything(client, auth, customer):
    """The cap is server-side — an oversized limit is rejected, not clamped
    silently, so a caller knows their request was not honoured."""
    assert (
        client.get(
            f"{API}/tickets?limit={MAX_LIMIT + 1}", headers=auth(customer)
        ).status_code
        == 422
    )
    assert (
        client.get(f"{API}/tickets?limit=100000", headers=auth(customer)).status_code
        == 422
    )
    assert client.get(f"{API}/tickets?limit=0", headers=auth(customer)).status_code == 422
    assert (
        client.get(f"{API}/tickets?offset=-1", headers=auth(customer)).status_code == 422
    )
    assert (
        client.get(f"{API}/tickets?limit={MAX_LIMIT}", headers=auth(customer)).status_code
        == 200
    )


def test_default_limit_applies_when_unspecified(client, auth, customer, many_tickets):
    many_tickets(DEFAULT_LIMIT + 5)
    response = client.get(f"{API}/tickets", headers=auth(customer))

    assert len(response.json()) == DEFAULT_LIMIT
    assert response.headers["X-Total-Count"] == str(DEFAULT_LIMIT + 5)


def test_paging_respects_the_ownership_filter(
    client, auth, customer, other_customer, reference, many_tickets
):
    """The count must be of what this caller may see, not of every ticket."""
    many_tickets(4)
    client.post(
        f"{API}/tickets",
        headers=auth(other_customer),
        data={"subject": "theirs", "body": "b", "category_id": reference["category"].id},
    )

    response = client.get(f"{API}/tickets?limit=50", headers=auth(customer))
    assert response.headers["X-Total-Count"] == "4"
    assert "theirs" not in {t["subject"] for t in response.json()}


def test_paging_respects_the_untriaged_filter(
    client, auth, admin, reference, many_tickets
):
    ids = many_tickets(5)
    client.patch(
        f"{API}/tickets/{ids[0]}/triage",
        headers=auth(admin),
        json={
            "category_id": reference["category"].id,
            "priority": "low",
            "team_id": reference["team"].id,
        },
    )

    response = client.get(f"{API}/tickets?untriaged=true", headers=auth(admin))
    assert response.headers["X-Total-Count"] == "4"


def test_ordering_is_stable_across_pages(client, auth, customer, many_tickets):
    """Tickets created in the same instant must not shuffle between pages —
    the sort falls back to id, so paging can't drop or duplicate rows."""
    many_tickets(6)

    first = client.get(f"{API}/tickets?limit=3&offset=0", headers=auth(customer)).json()
    second = client.get(f"{API}/tickets?limit=3&offset=3", headers=auth(customer)).json()

    assert {t["id"] for t in first} & {t["id"] for t in second} == set()


def test_users_list_is_paginated_too(client, auth, admin):
    response = client.get(f"{API}/users?limit=1", headers=auth(admin))
    assert response.status_code == 200
    assert len(response.json()) <= 1
    assert "X-Total-Count" in response.headers
