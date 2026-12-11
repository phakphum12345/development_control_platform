"""Explicit existing-file connection factory for the canonical identity store."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from urllib.parse import quote

from .identity_migrations import configure_identity_connection, validate_identity_schema


class IdentityStoreUnavailable(RuntimeError):
    """The configured canonical identity store is not safely available."""


def open_identity_database(database: str) -> sqlite3.Connection:
    """Open an existing identity DB only; never create a file or apply migrations."""
    if not isinstance(database, str) or not database or database == ":memory:":
        raise IdentityStoreUnavailable("Canonical identity store path is not configured")
    path = Path(database)
    if not path.is_file():
        raise IdentityStoreUnavailable("Canonical identity store is unavailable")
    try:
        # mode=rw is essential: sqlite3's default mode would silently create a DB.
        uri = "file:" + quote(str(path.resolve()), safe="/:") + "?mode=rw"
        connection = sqlite3.connect(uri, uri=True, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=10000")
        configure_identity_connection(connection)
        validate_identity_schema(connection)
        return connection
    except Exception as exc:
        try:
            connection.close()
        except (UnboundLocalError, AttributeError):
            pass
        raise IdentityStoreUnavailable("Canonical identity store failed validation") from exc
