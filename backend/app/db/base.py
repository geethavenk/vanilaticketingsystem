"""Declarative base. Kept separate from the session so Alembic can import the
metadata without opening a connection."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
