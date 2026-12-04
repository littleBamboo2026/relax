"""DOM-level frontend check (T29-T34), driven through jsdom against a real server.

Requires ``npm install`` (jsdom). Skipped when node or jsdom is missing.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from backend import server

REPO_ROOT = Path(__file__).resolve().parent.parent
CHECK_SCRIPT = REPO_ROOT / "tests" / "check_frontend_dom.mjs"
NODE = shutil.which("node")
JSDOM_DIR = REPO_ROOT / "node_modules" / "jsdom"


@unittest.skipUnless(NODE, "node is not installed")
@unittest.skipUnless(JSDOM_DIR.exists(), "jsdom is not installed (run: npm install)")
class FrontendDomTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        db_path = Path(cls._tmp.name) / "dom.db"
        cls.httpd = server.create_server("127.0.0.1", 0, str(db_path))
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls._tmp.cleanup()

    def test_dom_interactions(self) -> None:
        result = subprocess.run(
            [NODE, str(CHECK_SCRIPT), f"http://127.0.0.1:{self.port}"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        summary = json.loads(result.stdout.strip().splitlines()[-1])

        self.assertEqual(summary["view"], "2d")
        self.assertEqual(summary["rooms"], 6)
        self.assertEqual(summary["balconies"], 3)
        self.assertEqual(summary["yards"], 2)
        self.assertEqual(summary["seasonButtons"], 4)
        self.assertEqual(len(summary["roomLabels"]), 6)
        self.assertEqual(summary["balconyLabels"], 3)
        self.assertNotEqual(summary["explode"]["before"], summary["explode"]["after"])
        self.assertNotEqual(summary["winterTemp"], summary["summerTemp"])
        self.assertEqual(summary["kitchenOpacity"], "0.15")
        self.assertTrue(summary["labelsHidden"])
        self.assertEqual(summary["viewAfter3dAttempt"], "2d")
        self.assertEqual(summary["errors"], [])


if __name__ == "__main__":
    unittest.main()
