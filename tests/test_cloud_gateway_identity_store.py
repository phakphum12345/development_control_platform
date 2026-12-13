"""Fail-closed identity DB opening tests."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.identity_store import IdentityStoreUnavailable, open_identity_database


class IdentityStoreTests(unittest.TestCase):
    def test_missing_path_is_not_created(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing.sqlite"
            with self.assertRaises(IdentityStoreUnavailable):
                open_identity_database(str(missing))
            self.assertFalse(missing.exists())

    def test_existing_supported_database_opens_with_foreign_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "identity.sqlite"
            db = sqlite3.connect(path)
            try:
                apply_identity_migrations(db, now=1000)
            finally:
                db.close()
            opened = open_identity_database(str(path))
            try:
                self.assertEqual(opened.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            finally:
                opened.close()

    def test_existing_unsupported_database_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "wrong.sqlite"
            sqlite3.connect(path).close()
            with self.assertRaises(IdentityStoreUnavailable):
                open_identity_database(str(path))
            self.assertTrue(path.is_file())


if __name__ == "__main__":
    unittest.main()
