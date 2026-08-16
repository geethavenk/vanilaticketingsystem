"""Google Cloud Storage. Auth via the service account attached to Cloud Run."""

from app.storage.base import Storage


class GCSStorage(Storage):
    def __init__(self, bucket: str) -> None:
        from google.cloud import storage as gcs

        self.bucket = gcs.Client().bucket(bucket)

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.bucket.blob(key).upload_from_string(data, content_type=content_type)

    def get(self, key: str) -> bytes:
        return self.bucket.blob(key).download_as_bytes()
