import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from a7_dataset import drawing_lab, drawing_sessions, panel


class SharedDrawingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "library"
        self.scene = {"schema": drawing_lab.SCHEMA, "width": 96, "height": 96, "layers": []}
        self.token = "local-test-token-1234567890"
        self.headers = {"Authorization": "Bearer " + self.token}

    def payload(self, expected=0, scene=None):
        return {"id": "slime-001", "expected_revision": expected,
                "scene": self.scene if scene is None else scene}

    def test_read_does_not_create(self):
        with self.assertRaises(drawing_sessions.SessionMissing):
            drawing_sessions.read(self.root, "slime-001")
        self.assertFalse(self.root.exists())
        with self.assertRaises(ValueError):
            drawing_sessions.write(self.root, self.payload(scene={}))
        self.assertFalse(self.root.exists())

    def test_revision_and_persistence(self):
        first = drawing_sessions.write(self.root, self.payload())
        self.assertEqual(first["revision"], 1)
        changed = dict(self.scene, width=128)
        second = drawing_sessions.write(self.root, self.payload(1, changed))
        self.assertEqual(second["revision"], 2)
        with self.assertRaises(drawing_sessions.RevisionConflict):
            drawing_sessions.write(self.root, self.payload(1))
        self.assertEqual(drawing_sessions.read(self.root, "slime-001"), second)
        self.assertFalse(second["training_approved"])
        self.assertEqual(list(self.root.iterdir()), [self.root / "drawing-lab.sqlite3"])

    def test_concurrent_writes(self):
        drawing_sessions.write(self.root, self.payload())
        def attempt(width):
            try:
                return drawing_sessions.write(self.root, self.payload(1, dict(self.scene,width=width)))["revision"]
            except drawing_sessions.RevisionConflict:
                return 0
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt, [100, 120])), [0, 2])

    def test_http_auth_and_conflict(self):
        client = panel.create_app(self.root, self.token).test_client()
        base = "/api/v1/drawing-lab/sessions"
        self.assertEqual(client.get(base+"/slime-001").status_code, 401)
        self.assertEqual(client.get(base+"/slime-001",headers=self.headers).status_code, 404)
        self.assertFalse(self.root.exists())
        self.assertEqual(client.post(base,json=self.payload(),headers=self.headers).status_code,200)
        stale=client.post(base,json=self.payload(),headers=self.headers)
        self.assertEqual(stale.status_code,409)
        self.assertEqual(stale.json["current_revision"],1)
        self.assertEqual(client.get(base+"/slime-001",headers=self.headers).json["revision"],1)
        self.assertEqual(client.get(base+"/bad.id",headers=self.headers).status_code,400)
