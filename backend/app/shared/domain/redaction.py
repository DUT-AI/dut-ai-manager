"""Sensitive payload redaction helpers for structured logging.

Pure-Python utility used by the API exception handlers before any request body
or parameter dictionary is written to the logs. It never imports a web framework
or database driver.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

REDACTED_PLACEHOLDER = "***REDACTED***"

SENSITIVE_KEYS: frozenset[str] = frozenset(
    {
        "password",
        "old_password",
        "new_password",
        "token",
        "access_token",
        "refresh_token",
        "reset_token",
        "secret",
        "api_key",
        "authorization",
    }
)

_MAX_DEPTH = 64


def is_sensitive_key(key: object) -> bool:
    """Return ``True`` when a dictionary key must be redacted (case-insensitive)."""

    if not isinstance(key, str):
        return False
    return key.strip().lower() in SENSITIVE_KEYS


def redact_sensitive_data(value: Any, *, _depth: int = 0) -> Any:
    """Recursively replace sensitive values with :data:`REDACTED_PLACEHOLDER`.

    Supports plain dictionaries, nested lists/tuples and JSON encoded strings.
    Non-sensitive values and non-JSON strings are returned unchanged.
    """

    if _depth >= _MAX_DEPTH:
        return value

    if isinstance(value, Mapping):
        return {
            key: (
                REDACTED_PLACEHOLDER
                if is_sensitive_key(key)
                else redact_sensitive_data(item, _depth=_depth + 1)
            )
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [redact_sensitive_data(item, _depth=_depth + 1) for item in value]

    if isinstance(value, tuple):
        return tuple(redact_sensitive_data(item, _depth=_depth + 1) for item in value)

    if isinstance(value, str):
        stripped = value.strip()
        if not stripped or stripped[0] not in "[{":
            return value
        try:
            parsed = json.loads(stripped)
        except (TypeError, ValueError):
            return value
        if not isinstance(parsed, dict | list):
            return value
        return json.dumps(
            redact_sensitive_data(parsed, _depth=_depth + 1),
            ensure_ascii=False,
        )

    return value


__all__ = [
    "REDACTED_PLACEHOLDER",
    "SENSITIVE_KEYS",
    "is_sensitive_key",
    "redact_sensitive_data",
]
