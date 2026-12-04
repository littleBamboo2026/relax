"""Real-HTTP tests for the static server and API wiring (T25-T27).

Static-file checks are skipped until the frontend exists, so this suite is
meaningful at every stage; the full run in stage 8 exercises them.
"""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from backend import server

FRONTEND_INDEX = server.FRONTEND_DIR / "index.html"
FRONTEND_THREE = server.FRONTEND_DIR / "vendor" / "three.module.min.js"


class ServerTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls._tmp.name) / "test.db"
        cls.httpd = server.create_server("127.0.0.1", 0, str(cls.db_path))
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls._tmp.cleanup()

    def fetch(self, path: str) -> tuple[int, str, bytes]:
        url = f"http://127.0.0.1:{self.port}{path}"
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers.get("Content-Type", ""), exc.read()

    # --- T25 / T26 ---------------------------------------------------------

    @unittest.skipUnless(FRONTEND_INDEX.is_file(), "frontend not built yet")
    def test_t25_index_html(self) -> None:
        status, ctype, body = self.fetch("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"<html", body.lower())

    @unittest.skipUnless(FRONTEND_THREE.is_file(), "three.js not vendored yet")
    def test_t26_vendored_three(self) -> None:
        status, ctype, body = self.fetch("/vendor/three.module.min.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", ctype)
        self.assertGreater(len(body), 100_000)

    # --- T27 ---------------------------------------------------------------

    def test_t27_path_traversal_is_blocked(self) -> None:
        for path in ("/../backend/db.py", "/..%2fbackend%2fdb.py",
                     "/vendor/../../backend/db.py"):
            status, _, body = self.fetch(path)
            self.assertIn(status, (403, 404), path)
            self.assertNotIn(b"sqlite3", body, path)

    def test_missing_static_file_returns_json_404(self) -> None:
        status, ctype, body = self.fetch("/nope.js")
        self.assertEqual(status, 404)
        self.assertIn("application/json", ctype)
        self.assertIn("error", json.loads(body))

    # --- API over real HTTP -----------------------------------------------

    def test_health_over_http(self) -> None:
        status, ctype, body = self.fetch("/api/health")
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        payload = json.loads(body)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["rooms"], 6)

    def test_comfort_over_http(self) -> None:
        status, _, body = self.fetch("/api/comfort?season=summer")
        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertEqual(payload["season"]["id"], "summer")
        self.assertEqual(len(payload["rooms"]), 6)

    def test_unknown_api_path_over_http(self) -> None:
        status, _, body = self.fetch("/api/does-not-exist")
        self.assertEqual(status, 404)
        self.assertIn("error", json.loads(body))

    def test_post_to_static_path_is_rejected(self) -> None:
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/index.html", data=b"{}", method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as resp:
                status = resp.status
        except urllib.error.HTTPError as exc:
            status = exc.code
        self.assertEqual(status, 405)


if __name__ == "__main__":
    unittest.main()
