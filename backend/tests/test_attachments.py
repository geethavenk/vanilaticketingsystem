"""Upload validation and attachment access (RULES.md T1/C8)."""

import io

from app.core.config import settings
from tests.constants import API

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def _upload(client, headers, reference, filename, content_type, data=PNG):
    return client.post(
        f"{API}/tickets",
        headers=headers,
        data={
            "subject": "With attachment",
            "body": "see attached",
            "category_id": reference["category"].id,
        },
        files={"files": (filename, io.BytesIO(data), content_type)},
    )


def test_allowed_image_is_stored(client, auth, customer, reference, fake_storage):
    response = _upload(client, auth(customer), reference, "receipt.png", "image/png")
    assert response.status_code == 201, response.text

    attachments = response.json()["messages"][0]["attachments"]
    assert len(attachments) == 1
    assert attachments[0]["filename"] == "receipt.png"
    assert attachments[0]["content_type"] == "image/png"
    assert len(fake_storage.objects) == 1


def test_an_empty_file_is_skipped_not_stored(
    client, auth, customer, reference, fake_storage
):
    """A 0-byte file is dropped rather than stored as an empty attachment."""
    response = _upload(
        client, auth(customer), reference, "empty.png", "image/png", data=b""
    )
    assert response.status_code == 201
    assert response.json()["messages"][0]["attachments"] == []
    assert fake_storage.objects == {}


def test_disallowed_content_type_is_rejected(client, auth, customer, reference):
    response = _upload(
        client, auth(customer), reference, "payload.sh", "application/x-sh"
    )
    assert response.status_code == 415


def test_oversized_file_is_rejected(client, auth, customer, reference):
    too_big = b"0" * (settings.max_upload_bytes + 1)
    response = _upload(
        client, auth(customer), reference, "big.png", "image/png", data=too_big
    )
    assert response.status_code == 413


def test_storage_key_is_generated_not_client_supplied(
    client, auth, customer, reference, fake_storage
):
    """A path-traversal filename must not become a storage path."""
    response = _upload(
        client, auth(customer), reference, "../../../../etc/passwd", "image/png"
    )
    assert response.status_code == 201

    key = next(iter(fake_storage.objects))
    assert key.startswith("tickets/")
    assert ".." not in key

    # The original name survives only as a display label, stripped of path.
    stored = response.json()["messages"][0]["attachments"][0]
    assert stored["filename"] == "passwd"


def test_attachment_download_requires_ticket_access(
    client, auth, customer, other_customer, reference
):
    response = _upload(client, auth(customer), reference, "receipt.png", "image/png")
    ticket = response.json()
    tid = ticket["id"]
    aid = ticket["messages"][0]["attachments"][0]["id"]

    assert (
        client.get(
            f"{API}/tickets/{tid}/attachments/{aid}", headers=auth(customer)
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"{API}/tickets/{tid}/attachments/{aid}", headers=auth(other_customer)
        ).status_code
        == 404
    )
    assert client.get(f"{API}/tickets/{tid}/attachments/{aid}").status_code == 401


def test_attachment_cannot_be_fetched_via_a_different_ticket(
    client, auth, customer, reference
):
    """The attachment must belong to the ticket in the URL."""
    first = _upload(client, auth(customer), reference, "a.png", "image/png").json()
    second = client.post(
        f"{API}/tickets",
        headers=auth(customer),
        data={
            "subject": "second",
            "body": "b",
            "category_id": reference["category"].id,
        },
    ).json()

    aid = first["messages"][0]["attachments"][0]["id"]
    response = client.get(
        f"{API}/tickets/{second['id']}/attachments/{aid}", headers=auth(customer)
    )
    assert response.status_code == 404


def test_attachment_is_served_as_a_download(client, auth, customer, reference):
    ticket = _upload(client, auth(customer), reference, "r.png", "image/png").json()
    aid = ticket["messages"][0]["attachments"][0]["id"]
    response = client.get(
        f"{API}/tickets/{ticket['id']}/attachments/{aid}", headers=auth(customer)
    )
    assert response.headers["content-disposition"].startswith("attachment;")
