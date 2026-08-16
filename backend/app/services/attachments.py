"""Attachment handling. All validation is server-side (RULES.md C8)."""

import uuid
from pathlib import PurePosixPath

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Attachment, Message
from app.storage.base import get_storage


def _safe_filename(name: str | None) -> str:
    """Keep the basename for display only. Never used as a storage path."""
    base = PurePosixPath(name or "file").name.replace("\\", "_").strip()
    return base[:255] or "file"


def store_uploads(db: Session, message: Message, uploads: list[UploadFile]) -> None:
    if not uploads:
        return

    storage = get_storage()
    for upload in uploads:
        data = upload.file.read()

        if len(data) == 0:
            continue
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"{_safe_filename(upload.filename)} exceeds the "
                f"{settings.max_upload_bytes // 1024 // 1024}MB limit",
            )
        if upload.content_type not in settings.allowed_content_types:
            raise HTTPException(
                status_code=415,
                detail=f"File type {upload.content_type} is not allowed",
            )

        filename = _safe_filename(upload.filename)
        # Key is generated, never derived from client input.
        key = f"tickets/{message.ticket_id}/{uuid.uuid4().hex}"
        storage.put(key, data, upload.content_type)

        db.add(
            Attachment(
                message_id=message.id,
                storage_key=key,
                filename=filename,
                content_type=upload.content_type,
                size_bytes=len(data),
            )
        )
