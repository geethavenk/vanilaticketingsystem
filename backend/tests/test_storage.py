"""Storage adapter tests.

Only the local adapter and the factory are tested here — the cloud adapters
are thin SDK wrappers and testing them would need real cloud calls, which the
suite must never make (RULES.md T3). Their behaviour is covered by the
post-deploy smoke test instead.
"""

import pytest

from app.storage.base import Storage, get_storage
from app.storage.local import LocalStorage


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(str(tmp_path / "objects"))


def test_round_trips_bytes(storage):
    storage.put("tickets/1/abc123", b"file contents", "image/png")
    assert storage.get("tickets/1/abc123") == b"file contents"


def test_creates_nested_paths(storage, tmp_path):
    storage.put("tickets/42/deep/key", b"x", "text/plain")
    assert (tmp_path / "objects" / "tickets" / "42" / "deep" / "key").exists()


def test_overwrites_an_existing_key(storage):
    storage.put("k", b"first", "text/plain")
    storage.put("k", b"second", "text/plain")
    assert storage.get("k") == b"second"


@pytest.mark.parametrize(
    "key",
    [
        "../escaped",
        "../../etc/passwd",
        "tickets/../../../outside",
        "/etc/passwd",
    ],
)
def test_a_key_cannot_escape_the_storage_root(storage, key):
    """Keys are server-generated, but defence in depth (C8)."""
    with pytest.raises(ValueError, match="Invalid storage key"):
        storage.put(key, b"pwned", "text/plain")


def test_escaping_key_cannot_be_read_either(storage):
    with pytest.raises(ValueError, match="Invalid storage key"):
        storage.get("../../etc/passwd")


def test_reading_a_missing_key_raises(storage):
    with pytest.raises(FileNotFoundError):
        storage.get("tickets/1/never-written")


def test_the_factory_returns_the_configured_backend(monkeypatch, tmp_path):
    from app.core.config import settings

    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(settings, "storage_local_path", str(tmp_path))

    backend = get_storage()
    assert isinstance(backend, LocalStorage)
    assert isinstance(backend, Storage)


def test_an_unknown_backend_fails_loudly(monkeypatch):
    """Better to refuse to start than to silently write files nowhere."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "storage_backend", "dropbox")
    with pytest.raises(ValueError, match="Unknown storage_backend"):
        get_storage()


def test_cloud_backends_are_not_imported_unless_selected(monkeypatch, tmp_path):
    """Lazy imports keep a deploy from needing all three cloud SDKs."""
    import sys

    from app.core.config import settings

    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(settings, "storage_local_path", str(tmp_path))
    for module in ("boto3", "azure.storage.blob", "google.cloud.storage"):
        monkeypatch.delitem(sys.modules, module, raising=False)

    get_storage()  # must not raise ImportError

    assert "boto3" not in sys.modules
