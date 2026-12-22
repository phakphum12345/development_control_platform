"""Tests for durable OIDC transaction consumption and server-side sessions."""
import sqlite3
from concurrent.futures import ThreadPoolExecutor
import threading
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from tools.cloud_gateway.oidc_session_store import OIDCSessionError, OIDCSessionStore
from tools.cloud_gateway.oidc_session_migrations import (
    _verify_sqlite_backup,
    migrate_oidc_session_database, migrate_oidc_session_audience_database,
    migrate_oidc_session_identity_database,
)


class OIDCSessionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = OIDCSessionStore(str(Path(self.temp.name) / "auth.sqlite"), environment_id="test-main",
                                      session_ttl=3600, transaction_ttl=300)

    def tearDown(self):
        self.temp.cleanup()

    def test_transaction_is_bound_to_browser_and_consumed_once(self):
        self.store.save_transaction("state", "nonce", "verifier", "browser-a", now=1000)
        result = self.store.consume_transaction("state", "browser-a", now=1001)
        self.assertEqual(result, {"nonce": "nonce", "code_verifier": "verifier"})
        with self.assertRaises(OIDCSessionError):
            self.store.consume_transaction("state", "browser-a", now=1002)

    def test_transaction_rejects_wrong_browser_and_expiry(self):
        self.store.save_transaction("state-a", "nonce", "verifier", "browser-a", now=1000)
        with self.assertRaises(OIDCSessionError):
            self.store.consume_transaction("state-a", "browser-b", now=1001)
        self.store.save_transaction("state-b", "nonce", "verifier", "browser-a", now=1000)
        with self.assertRaises(OIDCSessionError):
            self.store.consume_transaction("state-b", "browser-a", now=1301)

    def test_session_lookup_csrf_rotation_and_logout_revocation(self):
        old, session = self.store.create_session("https://idp.example.test/tenant", "dcp-client", "subject-123", "operator", "principal-1", "tenant-1", "membership-1", now=1000)
        self.assertTrue(self.store.csrf_valid(old, "https://idp.example.test/tenant", "dcp-client", session["csrf_token"], now=1001))
        self.assertFalse(self.store.csrf_valid(old, "https://idp.example.test/tenant", "dcp-client", "attacker-token", now=1001))
        new, rotated = self.store.rotate_session(old, "https://idp.example.test/tenant", "dcp-client", now=1002)
        self.assertIsNone(self.store.get_session(old, "https://idp.example.test/tenant", "dcp-client", now=1003))
        self.assertEqual(self.store.get_session(new, "https://idp.example.test/tenant", "dcp-client", now=1003)["subject"], "subject-123")
        self.assertTrue(self.store.revoke_session(new, "https://idp.example.test/tenant", "dcp-client", now=1004))
        self.assertIsNone(self.store.get_session(new, "https://idp.example.test/tenant", "dcp-client", now=1005))

    def test_all_store_operations_close_their_sqlite_connections(self):
        connections = []
        original_connect = self.store._connect

        def tracked_connect():
            connection = original_connect()
            connections.append(connection)
            return connection

        with patch.object(self.store, "_connect", side_effect=tracked_connect):
            self.store.save_transaction("state-close", "nonce", "verifier", "browser", now=1000)
            self.store.consume_transaction("state-close", "browser", now=1001)
            session_id, session = self.store.create_session("https://idp.example.test/tenant", "dcp-client", "subject-close", "operator", "principal-1", "tenant-1", "membership-1", now=1000)
            self.assertIsNotNone(self.store.get_session(session_id, "https://idp.example.test/tenant", "dcp-client", now=1001))
            self.assertTrue(self.store.csrf_valid(session_id, "https://idp.example.test/tenant", "dcp-client", session["csrf_token"], now=1001))
            rotated_id, _ = self.store.rotate_session(session_id, "https://idp.example.test/tenant", "dcp-client", now=1002)
            self.assertTrue(self.store.revoke_session(rotated_id, "https://idp.example.test/tenant", "dcp-client", now=1003))

        self.assertGreaterEqual(len(connections), 7)
        for connection in connections:
            with self.assertRaises(sqlite3.ProgrammingError):
                connection.execute("SELECT 1")


    def test_environment_namespace_isolates_transactions_and_sessions(self):
        other = OIDCSessionStore(self.store.database, environment_id="test-other")
        self.store.save_transaction("state-env", "nonce-env", "verifier-env", "browser-env", now=1000)
        with self.assertRaises(OIDCSessionError):
            other.consume_transaction("state-env", "browser-env", now=1001)
        self.assertEqual(
            self.store.consume_transaction("state-env", "browser-env", now=1001)["nonce"],
            "nonce-env",
        )

        session_id, identity = self.store.create_session(
            "https://idp.example.test/tenant", "dcp-client", "subject-env", "owner", "principal-1", "tenant-1", "membership-1", now=1000
        )
        self.assertIsNone(other.get_session(
            session_id, "https://idp.example.test/tenant", "dcp-client", now=1001
        ))
        self.assertFalse(other.revoke_session(
            session_id, "https://idp.example.test/tenant", "dcp-client", now=1001
        ))
        with self.assertRaises(OIDCSessionError):
            other.rotate_session(
                session_id, "https://idp.example.test/tenant", "dcp-client", now=1001
            )
        self.assertIsNotNone(self.store.get_session(
            session_id, "https://idp.example.test/tenant", "dcp-client", now=1001
        ))
        self.assertEqual(identity["subject"], "subject-env")

    def test_environment_id_must_be_stable_and_safe(self):
        for invalid in ("", "two environments", "bad/id", "x" * 129):
            with self.subTest(environment_id=invalid), self.assertRaises(ValueError):
                OIDCSessionStore(self.store.database, environment_id=invalid)

    def test_session_binds_issuer_and_preserves_it_on_rotation(self):
        first, first_session = self.store.create_session("https://idp-one.example/tenant", "dcp-client", "same-sub", "owner", "principal-1", "tenant-1", "membership-1", now=1000)
        second, _ = self.store.create_session("https://idp-two.example/tenant", "dcp-client", "same-sub", "owner", "principal-2", "tenant-2", "membership-2", now=1000)
        self.assertEqual(self.store.get_session(first, "https://idp-one.example/tenant", "other-client", now=1001), None)
        self.assertFalse(self.store.csrf_valid(first, "https://idp-one.example/tenant", "other-client", "irrelevant-token", now=1001))
        self.assertIsNone(self.store.get_session(first, "https://idp-two.example/tenant", "dcp-client", now=1001))
        self.assertFalse(self.store.revoke_session(first, "https://idp-two.example/tenant", "dcp-client", now=1001))
        self.assertIsNotNone(self.store.get_session(first, "https://idp-one.example/tenant", "dcp-client", now=1001))
        self.assertFalse(self.store.csrf_valid(first, "https://idp-two.example/tenant", "dcp-client", first_session["csrf_token"], now=1001))
        with self.assertRaises(OIDCSessionError):
            self.store.rotate_session(first, "https://idp-two.example/tenant", "dcp-client", now=1001)
        self.assertEqual(self.store.get_session(first, "https://idp-one.example/tenant", "dcp-client", now=1001)["audience"], "dcp-client")
        self.assertEqual(self.store.get_session(first, "https://idp-one.example/tenant", "dcp-client", now=1001)["issuer"], "https://idp-one.example/tenant")
        self.assertEqual(self.store.get_session(second, "https://idp-two.example/tenant", "dcp-client", now=1001)["issuer"], "https://idp-two.example/tenant")
        with self.assertRaises(OIDCSessionError):
            self.store.rotate_session(first, "https://idp-one.example/tenant", "other-client", now=1001)
        rotated, identity = self.store.rotate_session(first, "https://idp-one.example/tenant", "dcp-client", now=1001)
        self.assertEqual(identity["issuer"], "https://idp-one.example/tenant")
        self.assertEqual(identity["audience"], "dcp-client")
        self.assertEqual(identity["principal_id"], "principal-1")
        self.assertEqual(identity["tenant_id"], "tenant-1")
        self.assertEqual(identity["membership_id"], "membership-1")
        self.assertEqual(self.store.get_session(rotated, "https://idp-one.example/tenant", "dcp-client", now=1002)["issuer"], "https://idp-one.example/tenant")
        self.assertEqual(self.store.get_session(rotated, "https://idp-one.example/tenant", "dcp-client", now=1002)["audience"], "dcp-client")

    def test_rejects_non_https_issuer(self):
        with self.assertRaises(OIDCSessionError):
            self.store.create_session("http://idp.example.test", "dcp-client", "subject", "owner", "principal-1", "tenant-1", "membership-1", now=1000)

    def test_expired_session_is_not_authenticated(self):
        session_id, _ = self.store.create_session("https://idp.example.test/tenant", "dcp-client", "subject-123", "owner", "principal-1", "tenant-1", "membership-1", now=1000)
        self.assertIsNone(self.store.get_session(session_id, "https://idp.example.test/tenant", "dcp-client", now=4600))

    def test_explicit_migration_preserves_legacy_rows_but_fails_them_closed(self):
        database = str(Path(self.temp.name) / "legacy.sqlite")
        legacy_id = "legacy-session-id-1234567890"
        legacy_hash = OIDCSessionStore._digest(legacy_id)
        db = sqlite3.connect(database)
        try:
            db.executescript("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                );
            """)
            db.execute(
                "INSERT INTO oidc_sessions VALUES(?,?,?,?,?,?,NULL)",
                (legacy_hash, "legacy-subject", "owner", "legacy-csrf", 1000, 9999999999),
            )
            db.commit()
        finally:
            db.close()
        legacy_store = OIDCSessionStore(database, environment_id="test-main", session_ttl=3600)
        self.assertIsNone(legacy_store.get_session(legacy_id, "https://idp.example.test/tenant", "dcp-client", now=1001))
        with self.assertRaises(OIDCSessionError):
            legacy_store.rotate_session(legacy_id, "https://idp.example.test/tenant", "dcp-client", now=1001)
        self.assertTrue(migrate_oidc_session_database(database))
        self.assertTrue(migrate_oidc_session_audience_database(database))
        self.assertTrue(migrate_oidc_session_identity_database(database))
        expected_backup_columns = {
            ".pre-issuer.bak": set(),
            ".pre-audience.bak": {"issuer"},
            ".pre-canonical-identity.bak": {"issuer", "audience"},
        }
        for suffix, expected_columns in expected_backup_columns.items():
            backup_path = database + suffix
            self.assertTrue(Path(backup_path).is_file())
            backup = sqlite3.connect(backup_path)
            try:
                self.assertEqual(
                    backup.execute("PRAGMA integrity_check").fetchone()[0], "ok"
                )
                backup_columns = {
                    row[1] for row in backup.execute("PRAGMA table_info(oidc_sessions)")
                }
                self.assertTrue(expected_columns.issubset(backup_columns))
                self.assertTrue(
                    {"principal_id", "tenant_id", "membership_id"}.isdisjoint(backup_columns)
                )
                if suffix == ".pre-issuer.bak":
                    self.assertTrue({"issuer", "audience"}.isdisjoint(backup_columns))
                elif suffix == ".pre-audience.bak":
                    self.assertNotIn("audience", backup_columns)
            finally:
                backup.close()
        self.assertFalse(migrate_oidc_session_database(database))
        self.assertFalse(migrate_oidc_session_audience_database(database))
        self.assertFalse(migrate_oidc_session_identity_database(database))
        self.assertIsNone(legacy_store.get_session(legacy_id, "https://idp.example.test/tenant", "dcp-client", now=1001))
        db = sqlite3.connect(database)
        try:
            row = db.execute(
                "SELECT subject,issuer FROM oidc_sessions WHERE session_hash=?",
                (legacy_hash,),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row, ("legacy-subject", None))
        new_id, _ = legacy_store.create_session(
            "https://idp.example.test/tenant", "dcp-client", "new-subject", "owner", "principal-1", "tenant-1", "membership-1", now=1002
        )
        self.assertEqual(
            legacy_store.get_session(new_id, "https://idp.example.test/tenant", "dcp-client", now=1003)["audience"], "dcp-client")
        self.assertEqual(
            legacy_store.get_session(new_id, "https://idp.example.test/tenant", "dcp-client", now=1003)["issuer"],
            "https://idp.example.test/tenant",
        )


    def test_backup_verification_rejects_failed_integrity_check(self):
        source = sqlite3.connect(":memory:")

        class CorruptBackup:
            def execute(self, statement):
                self.statement = statement
                return self

            def fetchall(self):
                return [("database disk image is malformed",)]

        backup = CorruptBackup()
        try:
            with self.assertRaisesRegex(RuntimeError, "failed integrity_check"):
                _verify_sqlite_backup(source, backup)
            self.assertEqual(backup.statement, "PRAGMA integrity_check")
        finally:
            source.close()

    def test_backup_verification_rejects_integrity_valid_but_different_snapshot(self):
        source = sqlite3.connect(":memory:")
        backup = sqlite3.connect(":memory:")
        try:
            source.execute("CREATE TABLE oidc_sessions (subject TEXT NOT NULL)")
            source.execute("INSERT INTO oidc_sessions(subject) VALUES('source-subject')")
            backup.execute("CREATE TABLE oidc_sessions (subject TEXT NOT NULL)")
            backup.execute("INSERT INTO oidc_sessions(subject) VALUES('different-subject')")
            self.assertEqual(
                backup.execute("PRAGMA integrity_check").fetchone()[0], "ok"
            )
            with self.assertRaisesRegex(RuntimeError, "does not match source snapshot"):
                _verify_sqlite_backup(source, backup)
        finally:
            source.close()
            backup.close()

    def test_migration_removes_unverified_backup_and_rolls_back_schema(self):
        database = str(Path(self.temp.name) / "unverified-backup.sqlite")
        backup_path = Path(database + ".pre-issuer.bak")
        db = sqlite3.connect(database)
        try:
            db.execute("""CREATE TABLE oidc_sessions (
                session_hash TEXT PRIMARY KEY,
                subject TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                csrf_secret TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                revoked_at INTEGER
            )""")
            db.commit()
        finally:
            db.close()

        with patch(
            "tools.cloud_gateway.oidc_session_migrations._verify_sqlite_backup",
            side_effect=RuntimeError("injected backup verification failure"),
        ):
            with self.assertRaisesRegex(RuntimeError, "injected backup verification failure"):
                migrate_oidc_session_database(database)

        self.assertFalse(backup_path.exists())
        db = sqlite3.connect(database)
        try:
            columns = {row[1] for row in db.execute("PRAGMA table_info(oidc_sessions)")}
        finally:
            db.close()
        self.assertNotIn("issuer", columns)


    def test_audience_migration_refuses_existing_backup_without_modifying_it(self):
        database = str(Path(self.temp.name) / "issuer-audience-collision.sqlite")
        backup_path = Path(database + ".pre-audience.bak")
        backup_contents = b"existing-audience-backup-must-not-be-overwritten"
        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER,
                    issuer TEXT
                )
            """)
            db.commit()
        finally:
            db.close()
        backup_path.write_bytes(backup_contents)
        with self.assertRaises(FileExistsError):
            migrate_oidc_session_audience_database(database)
        self.assertEqual(backup_path.read_bytes(), backup_contents)
        db = sqlite3.connect(database)
        try:
            columns = {row[1] for row in db.execute("PRAGMA table_info(oidc_sessions)")}
        finally:
            db.close()
        self.assertNotIn("audience", columns)


    def test_audience_migration_preserves_completed_backup_when_alter_fails(self):
        database = str(Path(self.temp.name) / "issuer-audience-alter-failure.sqlite")
        backup_path = Path(database + ".pre-audience.bak")
        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER,
                    issuer TEXT
                )
            """)
            db.commit()
        finally:
            db.close()

        original_connect = sqlite3.connect
        connect_count = 0

        class AlterFailingConnection:
            def __init__(self, connection):
                self.connection = connection
            def execute(self, sql, parameters=()):
                if sql.startswith("ALTER TABLE oidc_sessions ADD COLUMN audience"):
                    raise sqlite3.OperationalError("injected audience ALTER failure")
                return self.connection.execute(sql, parameters)
            def __getattr__(self, name):
                return getattr(self.connection, name)

        def connect_with_alter_failure(*args, **kwargs):
            nonlocal connect_count
            connect_count += 1
            connection = original_connect(*args, **kwargs)
            if connect_count == 1:
                return AlterFailingConnection(connection)
            return connection

        with patch(
            "tools.cloud_gateway.oidc_session_migrations.sqlite3.connect",
            side_effect=connect_with_alter_failure,
        ):
            with self.assertRaisesRegex(sqlite3.OperationalError, "injected audience ALTER failure"):
                migrate_oidc_session_audience_database(database)

        self.assertTrue(backup_path.is_file())
        backup = original_connect(str(backup_path))
        try:
            self.assertEqual(backup.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            backup_columns = {row[1] for row in backup.execute("PRAGMA table_info(oidc_sessions)")}
        finally:
            backup.close()
        self.assertNotIn("audience", backup_columns)

        db = original_connect(database)
        try:
            columns = {row[1] for row in db.execute("PRAGMA table_info(oidc_sessions)")}
        finally:
            db.close()
        self.assertNotIn("audience", columns)

    def test_migration_refuses_existing_backup_without_modifying_it(self):
        database = str(Path(self.temp.name) / "legacy-collision.sqlite")
        backup_path = Path(database + ".pre-issuer.bak")
        backup_contents = b"existing-backup-must-not-be-overwritten"

        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
            """)
            db.commit()
        finally:
            db.close()

        backup_path.write_bytes(backup_contents)

        with self.assertRaises(FileExistsError):
            migrate_oidc_session_database(database)

        self.assertEqual(backup_path.read_bytes(), backup_contents)

        db = sqlite3.connect(database)
        try:
            columns = {
                row[1]
                for row in db.execute("PRAGMA table_info(oidc_sessions)")
            }
        finally:
            db.close()

        self.assertNotIn("issuer", columns)

    def test_concurrent_migration_callers_are_serialized(self):
        database = str(Path(self.temp.name) / "legacy-concurrent.sqlite")
        backup_path = Path(database + ".pre-issuer.bak")

        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
            """)
            db.commit()
        finally:
            db.close()

        start = threading.Barrier(2)

        def migrate():
            start.wait(timeout=10)
            return migrate_oidc_session_database(database)

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(migrate) for _ in range(2)]
            results = [future.result(timeout=30) for future in futures]

        self.assertEqual(sorted(results), [False, True])
        self.assertTrue(backup_path.is_file())

        for db_path, expect_issuer in (
            (database, True),
            (str(backup_path), False),
        ):
            check = sqlite3.connect(db_path)
            try:
                self.assertEqual(
                    check.execute("PRAGMA integrity_check").fetchone()[0],
                    "ok",
                )
                columns = {
                    row[1]
                    for row in check.execute("PRAGMA table_info(oidc_sessions)")
                }
                self.assertEqual("issuer" in columns, expect_issuer)
            finally:
                check.close()

    def test_migration_preserves_completed_backup_when_alter_fails(self):
        database = str(Path(self.temp.name) / "legacy-alter-failure.sqlite")
        backup_path = Path(database + ".pre-issuer.bak")

        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
            """)
            db.commit()
        finally:
            db.close()

        original_connect = sqlite3.connect
        connect_count = 0

        class AlterFailingConnection:
            def __init__(self, connection):
                self.connection = connection

            def execute(self, sql, parameters=()):
                if sql.startswith(
                    "ALTER TABLE oidc_sessions ADD COLUMN issuer"
                ):
                    raise sqlite3.OperationalError(
                        "injected ALTER failure"
                    )
                return self.connection.execute(sql, parameters)

            def __getattr__(self, name):
                return getattr(self.connection, name)

        def connect_with_alter_failure(*args, **kwargs):
            nonlocal connect_count
            connect_count += 1
            connection = original_connect(*args, **kwargs)
            if connect_count == 1:
                return AlterFailingConnection(connection)
            return connection

        with patch(
            "tools.cloud_gateway.oidc_session_migrations.sqlite3.connect",
            side_effect=connect_with_alter_failure,
        ):
            with self.assertRaisesRegex(
                sqlite3.OperationalError, "injected ALTER failure"
            ):
                migrate_oidc_session_database(database)

        self.assertTrue(backup_path.is_file())

        backup = original_connect(str(backup_path))
        try:
            integrity = backup.execute("PRAGMA integrity_check").fetchone()[0]
            columns = {
                row[1]
                for row in backup.execute("PRAGMA table_info(oidc_sessions)")
            }
        finally:
            backup.close()

        self.assertEqual(integrity, "ok")
        self.assertNotIn("issuer", columns)

        db = original_connect(database)
        try:
            columns = {
                row[1]
                for row in db.execute("PRAGMA table_info(oidc_sessions)")
            }
        finally:
            db.close()

        self.assertNotIn("issuer", columns)

    def test_rejects_unverified_role_and_invalid_subject(self):
        for issuer in ("https://idp .example/tenant", "https://idp.example:/tenant"):
            with self.subTest(issuer=issuer), self.assertRaises(OIDCSessionError):
                self.store.create_session(issuer, "dcp-client", "subject", "owner", "principal-1", "tenant-1", "membership-1", now=1000)
        with self.assertRaises(OIDCSessionError):
            self.store.create_session("https://idp.example.test/tenant", "dcp-client", "subject", "admin", "principal-1", "tenant-1", "membership-1", now=1000)
        for subject in ("s" * 256, "é"):
            with self.subTest(subject_length=len(subject)), self.assertRaises(OIDCSessionError):
                self.store.create_session("https://idp.example.test/tenant", "dcp-client", subject, "owner", "principal-1", "tenant-1", "membership-1", now=1000)
        with self.assertRaises(OIDCSessionError):
            self.store.create_session("https://idp.example.test/tenant", "dcp-client", "", "owner", "principal-1", "tenant-1", "membership-1", now=1000)

    def test_migration_rejects_issuer_with_wrong_type_or_not_null(self):
        for declaration in ("issuer INTEGER", "issuer TEXT NOT NULL"):
            with self.subTest(declaration=declaration):
                database = str(Path(self.temp.name) / ("bad-" + str(abs(hash(declaration))) + ".sqlite"))
                db = sqlite3.connect(database)
                try:
                    db.execute(f"""
                        CREATE TABLE oidc_sessions (
                            session_hash TEXT PRIMARY KEY,
                            issuer {declaration.split(" ", 1)[1]},
                            subject TEXT NOT NULL,
                            role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                            csrf_secret TEXT NOT NULL,
                            created_at INTEGER NOT NULL,
                            expires_at INTEGER NOT NULL,
                            revoked_at INTEGER
                        )
                    """)
                    db.commit()
                finally:
                    db.close()
                with self.assertRaises(RuntimeError):
                    migrate_oidc_session_database(database)
                self.assertFalse(Path(database + ".pre-issuer.bak").exists())

    def test_migration_rejects_missing_or_unexpected_legacy_columns(self):
        database = str(Path(self.temp.name) / "malformed-legacy.sqlite")
        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL
                )
            """)
            db.commit()
        finally:
            db.close()
        with self.assertRaises(RuntimeError):
            migrate_oidc_session_database(database)
        self.assertFalse(Path(database + ".pre-issuer.bak").exists())

    def test_runtime_fails_closed_on_malformed_current_schema(self):
        database = str(Path(self.temp.name) / "malformed-current.sqlite")
        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    issuer TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
            """)
            db.commit()
        finally:
            db.close()
        malformed_store = OIDCSessionStore(database, environment_id="test-main", session_ttl=3600)
        self.assertIsNone(malformed_store.get_session("any-session-handle", "https://idp.example.test/tenant", "dcp-client", now=1001))
        with self.assertRaises(OIDCSessionError):
            malformed_store.create_session(
                "https://idp.example.test/tenant", "dcp-client", "subject", "owner", now=1001
            )


    def test_migration_rejects_role_check_hidden_in_sql_comment(self):
        database = str(Path(self.temp.name) / "commented-role-check.sqlite")
        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(1) /* CHECK(role IN ('owner','operator')) */,
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
            """)
            db.commit()
        finally:
            db.close()

        with self.assertRaisesRegex(RuntimeError, "role constraint"):
            migrate_oidc_session_database(database)
        self.assertFalse(Path(database + ".pre-issuer.bak").exists())

    def test_runtime_rejects_current_role_check_hidden_in_sql_comment(self):
        database = str(Path(self.temp.name) / "commented-current-role-check.sqlite")
        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    issuer TEXT,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(1) /* CHECK(role IN ('owner','operator')) */,
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
            """)
            db.commit()
        finally:
            db.close()

        malformed_store = OIDCSessionStore(database, environment_id="test-main", session_ttl=3600)
        self.assertIsNone(malformed_store.get_session("any-session-handle", "https://idp.example.test/tenant", "dcp-client", now=1001))
        with self.assertRaises(OIDCSessionError):
            malformed_store.create_session(
                "https://idp.example.test/tenant", "dcp-client", "subject", "owner", now=1001
            )


    def test_migration_rejects_role_check_text_inside_sql_literals(self):
        for literal in ("'CHECK(role IN (''owner'',''operator''))'",
                        '"CHECK(role IN (\'owner\',\'operator\'))"'):
            with self.subTest(literal=literal):
                database = str(Path(self.temp.name) / ("literal-" + str(abs(hash(literal))) + ".sqlite"))
                db = sqlite3.connect(database)
                try:
                    db.execute("""
                        CREATE TABLE oidc_sessions (
                            session_hash TEXT PRIMARY KEY,
                            subject TEXT NOT NULL,
                            role TEXT NOT NULL CHECK(1),
                            csrf_secret TEXT NOT NULL,
                            created_at INTEGER NOT NULL,
                            expires_at INTEGER NOT NULL,
                            revoked_at INTEGER,
                            CHECK(""" + literal + """ OR 1)
                        )
                    """)
                    db.commit()
                finally:
                    db.close()
                with self.assertRaisesRegex(RuntimeError, "role constraint"):
                    migrate_oidc_session_database(database)
                self.assertFalse(Path(database + ".pre-issuer.bak").exists())

    def test_runtime_rejects_role_check_text_inside_sql_literals(self):
        database = str(Path(self.temp.name) / "literal-current.sqlite")
        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    issuer TEXT,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(1),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER,
                    CHECK('CHECK(role IN (''owner'',''operator''))' OR 1)
                )
            """)
            db.commit()
        finally:
            db.close()
        malformed_store = OIDCSessionStore(database, environment_id="test-main", session_ttl=3600)
        self.assertIsNone(malformed_store.get_session("any-session-handle", "https://idp.example.test/tenant", "dcp-client", now=1001))
        with self.assertRaises(OIDCSessionError):
            malformed_store.create_session(
                "https://idp.example.test/tenant", "dcp-client", "subject", "owner", now=1001
            )


    def test_migration_rejects_uppercase_role_literals_under_binary_collation(self):
        database = str(Path(self.temp.name) / "uppercase-role-legacy.sqlite")
        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('OWNER','OPERATOR')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
            """)
            db.commit()
        finally:
            db.close()

        with self.assertRaisesRegex(RuntimeError, "role constraint"):
            migrate_oidc_session_database(database)
        self.assertFalse(Path(database + ".pre-issuer.bak").exists())

    def test_runtime_rejects_uppercase_role_literals_under_binary_collation(self):
        database = str(Path(self.temp.name) / "uppercase-role-current.sqlite")
        db = sqlite3.connect(database)
        try:
            db.execute("""
                CREATE TABLE oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    issuer TEXT,
                    subject TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('OWNER','OPERATOR')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )
            """)
            db.commit()
        finally:
            db.close()

        malformed_store = OIDCSessionStore(database, environment_id="test-main", session_ttl=3600)
        self.assertIsNone(malformed_store.get_session("any-session-handle", "https://idp.example.test/tenant", "dcp-client", now=1001))
        with self.assertRaises(OIDCSessionError):
            malformed_store.create_session(
                "https://idp.example.test/tenant", "dcp-client", "subject", "owner", now=1001
            )


if __name__ == "__main__":
    unittest.main()
