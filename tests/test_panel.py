import base64
import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from a7_dataset import panel,job_queue
from a7_dataset.batch import digest

class PanelTests(unittest.TestCase):
    def test_presets_and_preview(self):
        for profile,family in (("extended","ellipsoid"),("objects-v2","sword"),("anatomy-v1","balanced")):
            result=panel.route(".", "POST","/api/v1/preset",{"profile":profile,"family":family,"seed":729,"size":96})
            self.assertEqual(result["status"],"review_required")
            self.assertFalse(result["training_approved"])
            self.assertEqual(digest(base64.b64decode(result["image"]["png_base64"])),result["image"]["sha256"])
            self.assertEqual(panel.preview({"recipe":result["recipe"]})["recipe_sha256"],result["recipe_sha256"])
        with self.assertRaises(ValueError):
            panel.preset({"profile":"anatomy-v1","family":"long_limbed","seed":729,"size":96})
        with self.assertRaises(ValueError):
            panel.strict_json(b'{"a":1,"a":2}')
    def test_http_auth_and_explicit_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            token="local-test-token-1234567890"
            server=ThreadingHTTPServer(("127.0.0.1",0),panel.handler(root,token))
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            base="http://127.0.0.1:"+str(server.server_port)
            def call(path,data=None,auth=True):
                headers={"Content-Type":"application/json"}
                if auth:
                    headers["Authorization"]="Bearer "+token
                with urlopen(Request(base+path,None if data is None else json.dumps(data).encode(),headers)) as r:
                    return json.load(r)
            try:
                with self.assertRaises(HTTPError) as err:
                    call("/api/v1/catalog",auth=False)
                self.assertEqual(err.exception.code,401)
                self.assertEqual(call("/api/v1/jobs"),[])
                call("/api/v1/jobs",{"id":"j","request":{"operation":"generate","parameters":
                     {"name":"a","kind":"anatomy","size":64,"count":5,"recipes_only":True}}})
                self.assertEqual(job_queue.get(root,"j")["status"],"queued")
                self.assertFalse((root/"datasets").exists())
                with self.assertRaises(HTTPError):
                    call("/api/v1/run-next",{})
                self.assertEqual(call("/api/v1/run-next",{"confirm":True})["status"],"completed")
                self.assertEqual(len(call("/api/v1/catalog")["datasets"]),1)
                with urlopen(base+"/") as r:
                    self.assertIn(b"A7 Dataset Forge",r.read())
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
