"""Explicit, offline migration for OIDC session issuer binding."""
from __future__ import annotations

import argparse
import hashlib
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
_AUDIENCE_COLUMNS = {
    **_CURRENT_COLUMNS,
    "audience": ("TEXT", 0, 0),
}
_IDENTITY_COLUMNS = {
    **_AUDIENCE_COLUMNS,
    "principal_id": ("TEXT", 0, 0),
    "tenant_id": ("TEXT", 0, 0),
    "membership_id": ("TEXT", 0, 0),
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


def _has_supported_role_check(statement: str) -> bool:
    """Match the effective CHECK expression using SQL tokens, not quoted text."""
    sql = _without_sql_comments(statement)
    tokens = []
    index = 0
    while index < len(sql):
        char = sql[index]
        if char.isspace():
            index += 1
            continue
        if char == "'":
            index += 1
            value = []
            while index < len(sql):
                if sql[index] == "'":
                    if index + 1 < len(sql) and sql[index + 1] == "'":
                        value.append("'")
                        index += 2
                        continue
                    index += 1
                    break
                value.append(sql[index])
                index += 1
            else:
                raise RuntimeError("oidc_sessions schema contains an unterminated SQL string")
            tokens.append(("STRING", "".join(value)))
            continue
        if char in (chr(34), chr(96), "["):
            closing = "]" if char == "[" else char
            index += 1
            value = []
            while index < len(sql):
                if sql[index] == closing:
                    if closing != "]" and index + 1 < len(sql) and sql[index + 1] == closing:
                        value.append(closing)
                        index += 2
                        continue
                    index += 1
                    break
                value.append(sql[index])
                index += 1
            else:
                raise RuntimeError("oidc_sessions schema contains an unterminated quoted identifier")
            tokens.append(("IDENT", "".join(value).lower()))
            continue
        if char.isalnum() or char == "_":
            end = index + 1
            while end < len(sql) and (sql[end].isalnum() or sql[end] == "_"):
                end += 1
            tokens.append(("WORD", sql[index:end].lower()))
            index = end
            continue
        tokens.append(("PUNCT", char))
        index += 1
    expected = [("WORD", "check"), ("PUNCT", "("), ("WORD", "role"),
                ("WORD", "in"), ("PUNCT", "("), ("STRING", "owner"),
                ("PUNCT", ","), ("STRING", "operator"), ("PUNCT", ")"),
                ("PUNCT", ")")]
    return any(tokens[pos:pos + len(expected)] == expected
               for pos in range(len(tokens) - len(expected) + 1))

def validate_oidc_sessions_schema(db: sqlite3.Connection, *, require_issuer: bool,
                                  require_audience: bool = False, require_identity: bool = False) -> None:
    """Reject unknown or malformed session schemas without changing the database."""
    rows = db.execute("PRAGMA table_info(oidc_sessions)").fetchall()
    if not rows:
        raise RuntimeError("oidc_sessions table does not exist")
    actual = {
        row[1]: (str(row[2]).upper(), int(row[3]), int(row[5]))
        for row in rows
    }
    expected = (_IDENTITY_COLUMNS if require_identity else
                _AUDIENCE_COLUMNS if require_audience else
                _CURRENT_COLUMNS if require_issuer else _LEGACY_COLUMNS)
    if actual != expected:
        raise RuntimeError("oidc_sessions schema does not match the supported legacy/current contract")

    table = db.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='oidc_sessions'"
    ).fetchone()
    definition = table[0] if table and table[0] else ""
    if not _has_supported_role_check(definition):
        raise RuntimeError("oidc_sessions role constraint does not match the supported contract")


def _sqlite_dump_digest(db: sqlite3.Connection) -> str:
    """Hash a stable logical SQLite dump without exposing database contents."""
    digest = hashlib.sha256()
    for statement in db.iterdump():
        digest.update(statement.encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def _verify_sqlite_backup(source: sqlite3.Connection, backup: sqlite3.Connection) -> None:
    """Require both SQLite integrity and exact logical snapshot equality."""
    integrity = backup.execute("PRAGMA integrity_check").fetchall()
    if integrity != [("ok",)]:
        raise RuntimeError("OIDC session migration backup failed integrity_check")
    if _sqlite_dump_digest(source) != _sqlite_dump_digest(backup):
        raise RuntimeError("OIDC session migration backup does not match source snapshot")


def _create_verified_backup(source: sqlite3.Connection, backup_path: Path) -> None:
    """Create a new private backup and verify it before the migration may commit."""
    with closing(
        sqlite3.connect(str(backup_path), timeout=10, isolation_level=None)
    ) as backup:
        source.backup(backup)
        backup.commit()
        _verify_sqlite_backup(source, backup)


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
                has_identity = {"principal_id", "tenant_id", "membership_id"} <= actual_names
                validate_oidc_sessions_schema(
                    db,
                    require_issuer=True,
                    require_audience=("audience" in actual_names),
                    require_identity=has_identity,
                )
                db.rollback()
                return False

            validate_oidc_sessions_schema(db, require_issuer=False)
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            backup_fd = os.open(str(backup_path), flags, 0o600)
            backup_created = True
            os.close(backup_fd)

            with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as source:
                _create_verified_backup(source, backup_path)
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



def migrate_oidc_session_audience_database(database: str) -> bool:
    """Explicit offline migration adding nullable audience; legacy rows remain unauthenticated."""
    if not isinstance(database, str) or not database or database == ":memory:":
        raise ValueError("A durable existing OIDC session database path is required")
    path = Path(database)
    if not path.is_file():
        raise FileNotFoundError("OIDC session database does not exist; refusing to create it")
    prepare_private_sqlite_file(database)
    with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as db:
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("BEGIN IMMEDIATE")
        backup_path = Path(str(path) + ".pre-audience.bak")
        backup_created = False
        backup_complete = False
        try:
            rows = db.execute("PRAGMA table_info(oidc_sessions)").fetchall()
            if not rows:
                raise RuntimeError("oidc_sessions table does not exist")
            names = {row[1] for row in rows}
            if "audience" in names:
                has_identity = {"principal_id", "tenant_id", "membership_id"} <= names
                validate_oidc_sessions_schema(
                    db,
                    require_issuer=True,
                    require_audience=True,
                    require_identity=has_identity,
                )
                db.rollback()
                return False
            validate_oidc_sessions_schema(db, require_issuer=True)
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            backup_fd = os.open(str(backup_path), flags, 0o600)
            backup_created = True
            os.close(backup_fd)
            with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as source:
                _create_verified_backup(source, backup_path)
            backup_complete = True
            db.execute("ALTER TABLE oidc_sessions ADD COLUMN audience TEXT")
            validate_oidc_sessions_schema(db, require_issuer=True, require_audience=True)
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


def migrate_oidc_session_identity_database(database: str) -> bool:
    """Explicit offline additive migration; legacy sessions remain unauthenticated."""
    if not isinstance(database, str) or not database or database == ":memory:":
        raise ValueError("A durable existing OIDC session database path is required")
    path = Path(database)
    if not path.is_file():
        raise FileNotFoundError("OIDC session database does not exist; refusing to create it")
    prepare_private_sqlite_file(database)
    backup_path = Path(str(path) + ".pre-canonical-identity.bak")
    with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as db:
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("BEGIN IMMEDIATE")
        backup_created = False
        backup_complete = False
        try:
            names = {row[1] for row in db.execute("PRAGMA table_info(oidc_sessions)")}
            identity_names = {"principal_id", "tenant_id", "membership_id"}
            if identity_names <= names:
                validate_oidc_sessions_schema(db, require_issuer=True, require_audience=True, require_identity=True)
                db.rollback()
                return False
            if identity_names & names:
                raise RuntimeError("Partial canonical identity session migration; manual repair required")
            validate_oidc_sessions_schema(db, require_issuer=True, require_audience=True)
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            fd = os.open(str(backup_path), flags, 0o600)
            backup_created = True
            os.close(fd)
            with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as source:
                _create_verified_backup(source, backup_path)
            backup_complete = True
            db.execute("ALTER TABLE oidc_sessions ADD COLUMN principal_id TEXT")
            db.execute("ALTER TABLE oidc_sessions ADD COLUMN tenant_id TEXT")
            db.execute("ALTER TABLE oidc_sessions ADD COLUMN membership_id TEXT")
            validate_oidc_sessions_schema(db, require_issuer=True, require_audience=True, require_identity=True)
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
    parser.add_argument("--audience", action="store_true", help="Add audience to an issuer-bound schema")
    parser.add_argument("--canonical-identity", action="store_true", help="Add canonical identity references offline")
    args = parser.parse_args()
    changed = (migrate_oidc_session_identity_database(args.database) if args.canonical_identity else
               migrate_oidc_session_audience_database(args.database) if args.audience else
               migrate_oidc_session_database(args.database))
    print(("canonical identity columns added; legacy sessions remain unauthenticated" if args.canonical_identity else
           "audience column added; legacy sessions remain unauthenticated" if args.audience else
           "issuer column added; legacy sessions remain unauthenticated") if changed
          else ("canonical identity columns already exist; no changes made" if args.canonical_identity else
                "audience column already exists; no changes made" if args.audience else
                "issuer column already exists; no changes made"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
