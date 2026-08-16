"""Object storage interface.

The rest of the backend talks only to this (RULES.md C6) — there is no
`if cloud == "aws"` anywhere else. Implementations import their cloud SDK
lazily so a deploy only needs the one SDK it actually uses.
"""

from abc import ABC, abstractmethod


class Storage(ABC):
    @abstractmethod
    def put(self, key: str, data: bytes, content_type: str) -> None: ...

    @abstractmethod
    def get(self, key: str) -> bytes: ...


def get_storage() -> Storage:
    from app.core.config import settings

    backend = settings.storage_backend
    if backend == "local":
        from app.storage.local import LocalStorage

        return LocalStorage(settings.storage_local_path)
    if backend == "s3":
        from app.storage.s3 import S3Storage

        return S3Storage(settings.storage_bucket)
    if backend == "azure":
        from app.storage.azure_blob import BlobStorage

        return BlobStorage(settings.azure_account_name, settings.storage_bucket)
    if backend == "gcs":
        from app.storage.gcs import GCSStorage

        return GCSStorage(settings.storage_bucket)
    raise ValueError(f"Unknown storage_backend: {backend}")
