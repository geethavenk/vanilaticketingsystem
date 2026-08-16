"""Shared test constants."""

from app.core.config import settings

# Tests exercise the real, versioned URLs rather than a stripped-down alias,
# so a change to the prefix shows up here and nowhere else.
API = settings.api_v1_prefix
