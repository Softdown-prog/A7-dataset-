import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from a7_dataset import geometry_authoring, panel


def request(kernel, source):
    return {"schema": geometry_authoring.SCHEMA, "kernel": kernel, "source": source}


class GeometryAuthoringTests(unittest.TestCase):
    def test_split(self):
        result = geometry_authoring.execute(request("canvas", {
            "operation": "quadratic_split", "control_points": [[0,0],[1,2],[2,0]], "t": .5
        }))
        self.assertEqual(result["result"]["left_control_points"], [[0,0],[.5,1],[1,1]])
        self.assertEqual(result["result"]["right_control_points"], [[1,1],[1.5,1],[2,0]])
        self.assertFalse(result["art_approved"])

    def test_translate_and_region(self):
        p = {"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
             "commands":[{"op":"moveTo","args":[0,0]},{"op":"lineTo","args":[.25,.5]}]}
        out = geometry_authoring.execute(request("canvas", {
            "operation":"translate","source":p,"parameters":{"offset":[.25,.25]}
        }))["result"]
        self.assertEqual(out["program"]["commands"][1]["args"], [.5,.75])
        out = geometry_authoring.execute(request("region", {
            "operation":"intersection","grid":1000,"a_rect_grid":[0,0,500,500],
            "b_rect_grid":[250,250,750,750]
        }))["result"]
        self.assertEqual(out["cells_grid"], [[250,250,500,500]])

    def test_authenticated_api(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"library"
            token = "geometry-authoring-test-token"
            client = panel.create_app(root,token).test_client()
            path = "/api/v1/geometry-operation"
            headers = {"Authorization":"Bearer "+token}
            data = request("canvas", {"operation":"cubic_split",
                "control_points":[[0,0],[0,1],[1,1],[1,0]],"t":.5})
            self.assertEqual(client.post(path,json=data).status_code,401)
            res = client.post(path,json=data,headers=headers)
            self.assertEqual(res.status_code,200)
            self.assertEqual(res.json,geometry_authoring.execute(data))
            self.assertEqual(client.post(path,json=request("unknown",{}),headers=headers).status_code,400)
            self.assertFalse(root.exists())
