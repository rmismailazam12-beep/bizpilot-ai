import os
import secrets
import sqlite3
import unittest
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.auth import DEMO_ACCOUNTS, verify_password
from app.database import initialize
from app.bootstrap_cloud import secure_seed, DEMO_EMAIL


class HostedDemoTests(unittest.TestCase):

    def test_only_private_demo_account_enabled(self):
        password = secrets.token_urlsafe(32)

        with TemporaryDirectory() as directory:
            source = Path(directory) / "demo.sqlite3"
            initialize(source)

            with patch.dict(os.environ, {
                "BIZPILOT_DEMO_PASSWORD": password
            }):
                secure_seed(source)

            with closing(sqlite3.connect(source)) as con:
                users = con.execute(
                    "SELECT email, password_hash, active FROM users"
                ).fetchall()

                active = [u for u in users if u[2] == 1]

                self.assertEqual(len(active), 1)
                self.assertEqual(active[0][0], DEMO_EMAIL)
                self.assertTrue(
                    verify_password(password, active[0][1])
                )

                for email, _, old_password, _, _ in DEMO_ACCOUNTS:
                    user = next(u for u in users if u[0] == email)
                    self.assertFalse(
                        verify_password(old_password, user[1])
                    )

                marker = con.execute(
                    "SELECT value FROM metadata "
                    "WHERE key='cloud_demo_secured'"
                ).fetchone()

                self.assertEqual(marker, ("1",))


if __name__ == "__main__":
    unittest.main()
