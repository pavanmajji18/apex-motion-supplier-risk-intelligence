"""Deterministic canonical JSON hashing for audit logs and idempotency."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import Any


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if hasattr(value, "__dict__"):
        return value.__dict__
    return str(value)


def canonical_json(payload: Any) -> str:
    """Serialize any payload deterministically with sorted keys."""
    return json.dumps(payload, sort_keys=True, default=_json_default, ensure_ascii=True)


def canonical_sha256(payload: Any) -> str:
    """Compute SHA-256 hex digest of a canonically serialized payload."""
    encoded = canonical_json(payload).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
