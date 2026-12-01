"""Explicit, offline migration for OIDC session issuer binding."""
from __future__ import annotations

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from .sqlite_security import prepare_private_sqlite_file


def migrate_oidc_session_database(database: str) -> bool:
    """Add nullable issuer column; existing sessions remain NULL and fail closed."""
    if not isinstance(database, str) or not database or database == ":memory:":
        raise ValueError("A durable existing OIDC session database path is required")
    path = Path(database)
    if not path.is_file():
        raise FileNotFoundError("OIDC session database does not exist; refusing to create it")
    prepare_private_sqlite_file(database)
    with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as db:
        db.execute("PRAGMA busy_timeout=10000")
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='oidc_sessions'"
        )}
        if not tables:
            raise RuntimeError("oidc_sessions table does not exist")
        columns = {row[1] for row in db.execute("PRAGMA table_info(oidc_sessions)")}
        if "issuer" in columns:
            return False
        backup_path = Path(str(path) + ".pre-issuer.bak")

        # Serialize migration and re-check schema after acquiring the lock.
        db.execute("BEGIN IMMEDIATE")

        backup_created = False
        backup_complete = False
        try:
            columns = {
                row[1]
                for row in db.execute("PRAGMA table_info(oidc_sessions)")
            }
            if "issuer" in columns:
                db.rollback()
                return False

            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW

            backup_fd = os.open(str(backup_path), flags, 0o600)
            backup_created = True
            os.close(backup_fd)

            with closing(
                sqlite3.connect(database, timeout=10, isolation_level=None)
            ) as source, closing(
                sqlite3.connect(str(backup_path), timeout=10)
            ) as backup:
                source.backup(backup)

            backup_complete = True

            db.execute("ALTER TABLE oidc_sessions ADD COLUMN issuer TEXT")
            db.commit()

        except Exception:
            db.rollback()

            # Remove only an incomplete backup created by this invocation.
            # A completed backup is retained for recovery, even if migration
            # subsequently fails.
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
