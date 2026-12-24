"""Host header allowlist tests. The health route is exercised against SQLite."""
from contextlib import contextmanager
from importlib import reload
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import app.main

PRIVATE = ("backend.railway.internal", "frontend.railway.internal")
LOCAL = ("localhost", "127.0.0.1", "testserver")
PUBLIC = "demo.example.com"
UNEXPECTED = (
    "evil.example.com", "other.railway.internal", "railway.internal",
    "backend.railway.internal.evil.com", "sub." + PUBLIC, "healthcheck.railway.app",
)


@contextmanager
def main_module(origin=""):
    """Re-import app.main, since it reads the public origin at import time."""
    env = {"BIZPILOT_PUBLIC_ORIGIN": origin,
           "BIZPILOT_DATABASE": "postgresql" if origin else "sqlite"}
    try:
        with patch.dict(os.environ, env):
            yield reload(app.main)
    finally:
        reload(app.main)


class HostTests(unittest.TestCase):
    def statuses(self, module, hosts):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.sqlite3"
            with TestClient(module.create_app(path)) as client:
                return {host: client.get("/api/health", headers={"Host": host}).status_code
                        for host in hosts}

    def test_local_and_private_hosts_are_accepted(self):
        hosts = LOCAL + PRIVATE + ("localhost:8000", "backend.railway.internal:8000")
        with main_module() as module:
            self.assertEqual(self.statuses(module, hosts), dict.fromkeys(hosts, 200))

    def test_unexpected_hosts_are_rejected(self):
        hosts = UNEXPECTED + (PUBLIC,)
        with main_module() as module:
            self.assertEqual(self.statuses(module, hosts), dict.fromkeys(hosts, 400))

    def test_public_origin_adds_only_its_hostname(self):
        with main_module(f"https://{PUBLIC}:8443") as module:
            allowed = LOCAL + PRIVATE + (PUBLIC, PUBLIC + ":8443")
            self.assertEqual(self.statuses(module, allowed), dict.fromkeys(allowed, 200))
            self.assertEqual(self.statuses(module, UNEXPECTED), dict.fromkeys(UNEXPECTED, 400))

    def test_wildcard_public_origin_is_refused(self):
        for origin in ("https://*", "https://*.example.com"):
            with self.subTest(origin=origin), self.assertRaises(RuntimeError):
                with main_module(origin):
                    pass


if __name__ == "__main__":
    unittest.main()
