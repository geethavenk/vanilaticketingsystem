from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings

app = FastAPI(
    title="Ticketing System",
    version="0.1.0",
    openapi_url=f"{settings.api_v1_prefix}/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    """Liveness probe. Unversioned — the platform calls this, not clients."""
    return {"status": "ok"}


# Serve the built portal from the same origin as the API, when it is present.
#
# Mounted last so it cannot shadow the API routes or /health. The frontend
# uses a hash router, so every client-side path arrives here as "/" and no
# catch-all rewrite is needed.
if settings.static_dir and Path(settings.static_dir).is_dir():
    app.mount(
        "/",
        StaticFiles(directory=settings.static_dir, html=True),
        name="portal",
    )
