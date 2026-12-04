"""Headless frontend checks.

The 3D scene graph (frontend/js/villa3d.js) is pure, so it can be built and
driven in Node without a GPU or a DOM. The browser smoke test (page load, 2D
fallback, interactions) runs separately in a headless browser; its evidence is
recorded in docs/testing.md.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from backend import api, db

REPO_ROOT = Path(__file__).resolve().parent.parent
CHECK_SCRIPT = REPO_ROOT / "tests" / "check_villa3d.mjs"
NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node is not installed")
class Villa3DSceneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        conn = db.connect(":memory:")
        db.ensure_seeded(conn)
        try:
            _, cls.villa = api.handle("GET", "/api/villa", None, None, conn)
        finally:
            conn.close()
        cls._tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(cls.villa, cls._tmp)
        cls._tmp.close()

    def test_scene_graph_and_interactions(self) -> None:
        result = subprocess.run(
            [NODE, str(CHECK_SCRIPT), self._tmp.name],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        summary = json.loads(result.stdout.strip().splitlines()[-1])

        self.assertEqual(summary["rooms"], 6)
        self.assertEqual(summary["balconies"], 3)
        self.assertEqual(summary["yards"], 2)
        self.assertEqual(
            summary["plants"], sum(len(yard["plants"]) for yard in self.villa["yards"])
        )
        self.assertAlmostEqual(summary["explode"]["floorDy"], 4.0, places=3)
        self.assertAlmostEqual(summary["explode"]["wallDz"], 2.2, places=3)
        self.assertNotEqual(summary["lawn"]["summer"], summary["lawn"]["winter"])
        self.assertEqual(summary["scoreColor"]["hundred"], "#4caf50")


if __name__ == "__main__":
    unittest.main()
