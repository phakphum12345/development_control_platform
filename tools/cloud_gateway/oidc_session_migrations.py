"""Explicit, offline migration for OIDC session issuer binding."""
from __future__ import annotations

import argparse
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from .sqlite_security import prepare_private_sqlite_file


_LEGACY_COLUMNS = {
    "session_hash": ("TEXT", 0, 1),
    "subject": ("TEXT", 1, 0),
    "role": ("TEXT", 1, 0),
    "csrf_secret": ("TEXT", 1, 0),
    "created_at": ("INTEGER", 1, 0),
    "expires_at": ("INTEGER", 1, 0),
    "revoked_at": ("INTEGER", 0, 0),
}
_CURRENT_COLUMNS = {
    **_LEGACY_COLUMNS,
    "issuer": ("TEXT", 0, 0),
}


def _without_sql_comments(statement: str) -> str:
    """Remove SQLite comments without treating comment markers inside quotes as comments."""
    result = []
    index = 0
    quote = None
    length = len(statement)

    while index < length:
        char = statement[index]
        next_char = statement[index + 1] if index + 1 < length else ""

        if quote is not None:
            result.append(char)
            if quote == "]":
                if char == "]":
                    quote = None
            elif char == quote:
                if next_char == quote and quote in ("'", '"', "`"):
                    result.append(next_char)
                    index += 1
                else:
                    quote = None
            index += 1
            continue

        if char in ("'", '"', "`"):
            quote = char
            result.append(char)
            index += 1
            continue
        if char == "[":
            quote = "]"
            result.append(char)
            index += 1
            continue
        if char == "-" and next_char == "-":
            newline = statement.find("\n", index + 2)
            index = length if newline < 0 else newline + 1
            result.append(" ")
            continue
        if char == "/" and next_char == "*":
            end = statement.find("*/", index + 2)
            if end < 0:
                raise RuntimeError("oidc_sessions schema contains an unterminated SQL comment")
            index = end + 2
            result.append(" ")
            continue

        result.append(char)
        index += 1

    return "".join(result)


def validate_oidc_sessions_schema(db: sqlite3.Connection, *, require_issuer: bool) -> None:
    """Reject unknown or malformed session schemas without changing the database."""
    rows = db.execute("PRAGMA table_info(oidc_sessions)").fetchall()
    if not rows:
        raise RuntimeError("oidc_sessions table does not exist")
    actual = {
        row[1]: (str(row[2]).upper(), int(row[3]), int(row[5]))
        for row in rows
    }
    expected = _CURRENT_COLUMNS if require_issuer else _LEGACY_COLUMNS
    if actual != expected:
        raise RuntimeError("oidc_sessions schema does not match the supported legacy/current contract")

    table = db.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='oidc_sessions'"
    ).fetchone()
    definition = table[0] if table and table[0] else ""
    normalized = re.sub(r"\\s+", " ", _without_sql_comments(definition)).lower()
    if not re.search(r"check\\s*\\(\\s*role\\s+in\\s*\\(\\s*'owner'\\s*,\\s*'operator'\\s*\\)\\s*\\)", normalized):
        raise RuntimeError("oidc_sessions role constraint does not match the supported contract")


def migrate_oidc_session_database(database: str) -> bool:
    """Add nullable issuer column only to the exact supported legacy schema."""
    if not isinstance(database, str) or not database or database == ":memory:":
        raise ValueError("A durable existing OIDC session database path is required")
    path = Path(database)
    if not path.is_file():
        raise FileNotFoundError("OIDC session database does not exist; refusing to create it")
    prepare_private_sqlite_file(database)
    with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as db:
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("BEGIN IMMEDIATE")
        backup_path = Path(str(path) + ".pre-issuer.bak")
        backup_created = False
        backup_complete = False
        try:
            rows = db.execute("PRAGMA table_info(oidc_sessions)").fetchall()
            if not rows:
                raise RuntimeError("oidc_sessions table does not exist")
            actual_names = {row[1] for row in rows}
            if "issuer" in actual_names:
                validate_oidc_sessions_schema(db, require_issuer=True)
                db.rollback()
                return False

            validate_oidc_sessions_schema(db, require_issuer=False)
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            backup_fd = os.open(str(backup_path), flags, 0o600)
            backup_created = True
            os.close(backup_fd)

            with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as source, closing(
                sqlite3.connect(str(backup_path), timeout=10)
            ) as backup:
                source.backup(backup)
            backup_complete = True

            db.execute("ALTER TABLE oidc_sessions ADD COLUMN issuer TEXT")
            validate_oidc_sessions_schema(db, require_issuer=True)
            db.commit()
        except Exception:
            db.rollback()
            if backup_created and not backup_complete:
                try:
                    backup_path.unlink()
                except OSError:
                    pass
            raise
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, help="Existing DCP OIDC SQLite database")
    args = parser.parse_args()
    changed = migrate_oidc_session_database(args.database)
    print("issuer column added; legacy sessions remain unauthenticated" if changed
          else "issuer column already exists; no changes made")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
