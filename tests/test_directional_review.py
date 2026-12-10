import tempfile
import unittest
from pathlib import Path
import base64
from a7_dataset import directional_review as review,panel
from a7_dataset.batch import digest

class DirectionalReviewTests(unittest.TestCase):
    def test_actual_diagnostics(self):
        r=review.review("balanced",729,96)
        self.assertEqual(set(r["views"]),{"south","east","north","west"})
        self.assertFalse(r["art_approved"])
        self.assertFalse(r["asset_forge_validated"])
        for v in r["views"].values():
            self.assertEqual(len(v["geometry"]["parts"]),16)
            for entry in v["geometry"]["parts"].values():
                if "error" not in entry:
                    self.assertLessEqual(entry["visible_pixels"],entry["support_pixels"])
                    self.assertTrue(0<=entry["visibility_fraction"]<=1)
            if "image" in v:
                self.assertEqual(v["result"]["status"],"review_required")
                self.assertEqual(digest(base64.b64decode(v["image"]["png_base64"])),v["image"]["sha256"])
            else:
                self.assertEqual(v["result"]["status"],"rejected")
        self.assertEqual("sheet" in r,r["job"] is not None)
    def test_panel_read_only_and_auth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="directional-review-token-123456"
            app=panel.create_app(root,token)
            client=app.test_client()
            data={"family":"balanced","seed":729,"size":96}
            self.assertEqual(client.post("/api/v1/directional-preview",json=data).status_code,401)
            auth={"Authorization":"Bearer "+token}
            response=client.post("/api/v1/directional-preview",headers=auth,json=data)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json["schema"],review.SCHEMA)
            self.assertFalse(root.exists())
            self.assertEqual(client.post("/api/v1/directional-preview",headers=auth,json={**data,"family":"long_limbed"}).status_code,400)
            self.assertIn(b'id="directionPreview"',client.get("/").data)
    def test_benchmark_counts(self):
        r=review.benchmark(5,729)
        self.assertEqual(r["accepted"]+r["rejected"],5)
        self.assertEqual(len(r["records"]),5)
        for d,counts in r["directions"].items():
            self.assertEqual(sum(counts.values()),5,d)
