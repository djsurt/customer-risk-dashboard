"""Single source of 'now'. Naive UTC keeps all timestamp comparisons consistent
(SQLite stores naive datetimes) while avoiding the deprecated datetime.utcnow()."""

from __future__ import annotations

from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
