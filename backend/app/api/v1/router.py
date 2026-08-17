"""v1 API surface. Adding a v2 later means a sibling package, not edits here."""

from fastapi import APIRouter

from app.api.v1 import auth, meta, tickets, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(meta.router)
api_router.include_router(tickets.router)
api_router.include_router(users.router)
