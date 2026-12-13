from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from a7_dataset import panel
from a7_dataset.graphics_core import effect_animation as animation


class EffectAnimationPanelTests(unittest.TestCase):
    def test_batch_range_and_reuse(self):
        clip=animation.example()
        for start,count in ((-1,1),(0,0),(0,5),(11,2),(True,1)):
            with patch.object(animation,"Prepared") as prepare:
                with self.assertRaises(ValueError):
                    animation.batch_preview({"clip":clip,"start":start,"count":count})
                prepare.assert_not_called()
        with patch.object(animation,"Prepared") as prepare:
            instance=prepare.return_value
            instance.clip_hash="a"*64
            instance.frame.side_effect=lambda i: ({"frame":i,"composition":{"channels":{
                "effects":{"bytes":1}}}},{"frame":i},{"effects":b"x"})
            result=animation.batch_preview({"clip":clip,"start":2,"count":4})
            prepare.assert_called_once_with(clip)
            self.assertEqual([x.args[0] for x in instance.frame.call_args_list],[2,3,4,5])
            self.assertEqual(result["schema"],animation.BATCH)
            self.assertFalse(result["training_approved"])
            self.assertEqual(result["frames"][0]["images"]["effects"]["png_base64"],"eA==")

    def test_auth_template_and_presets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="local-test-token-1234567890"
            client=panel.create_app(root,token).test_client()
            page=client.get("/",environ_overrides={"SCRIPT_NAME":"/dataset-forge"})
            self.assertEqual(page.status_code,200)
            for ident in ("graphicsEffectStudio","geaClip","geaRender","geaPlay","geaSeek",
                          "geaLeft","geaRight","geaDownloadManifest"):
                self.assertIn(('id="'+ident+'"').encode(),page.data)
            self.assertIn(b"/dataset-forge/api/v1/",page.data)
            self.assertNotIn(token.encode(),page.data)
            policy=page.headers["Content-Security-Policy"]
            self.assertIn("img-src 'self' data: blob:",policy)
            self.assertIn("object-src 'none'",policy)
            self.assertIn("default-src 'self'",policy)
            url="/api/v1/graphics-effect-animation-batch"
            self.assertEqual(client.post(url,json={}).status_code,401)
            headers={"Authorization":"Bearer "+token}
            self.assertEqual(client.post(url,json={},headers=headers).status_code,400)
            cap=client.get("/api/v1/capabilities",headers=headers).json["graphics_effect_animation"]
            self.assertEqual(cap["batchSchema"],animation.BATCH)
            self.assertEqual(cap["maxBatchFrames"],4)
            for family in animation.temporal.OPERATORS:
                response=client.post("/api/v1/graphics-effect-animation-preset",headers=headers,json={"family":family})
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json["effect"]["family"],family)
            self.assertFalse(root.exists())
