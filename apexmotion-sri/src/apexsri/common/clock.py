"""UTC time utilities."""

from __future__ import annotations

from datetime import datetime, timezone


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format with explicit Z offset."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
