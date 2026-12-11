"""Foundation authoring: explicit inputs, original curriculum validation, no corpus writes."""
import copy
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from a7_dataset import foundation_authoring, foundation_geometry, geometry_authoring


EXAMPLES = {
    "point": {"position": [.5, .5]},
    "segment": {"start": [.2, .3], "end": [.8, .7]},
    "polyline": {"vertices": [[.2,.3], [.4,.6], [.7,.4]]},
    "quadratic": {"control_points": [[.2,.5], [.5,.2], [.8,.5]]},
    "cubic": {"control_points": [[.2,.5], [.3,.2], [.7,.8], [.8,.5]]},
    "circle": {"center": [.5,.5], "radius": .2},
    "ellipse": {"center": [.5,.5], "radii": [.3,.15], "angle": .4},
    "rectangle": {"origin": [.2,.3], "width": .5, "height": .4},
    "triangle": {"vertices": [[.2,.7], [.5,.2], [.8,.7]]},
    "regular_polygon": {"center": [.5,.5], "radius": .2, "angle": .3, "sides": 6},
}


def envelope(family, params):
    return {"schema": geometry_authoring.SCHEMA, "kernel": "foundation",
            "source": {"family": family, "parameters": params}}


class FoundationAuthoringTests(unittest.TestCase):
    def test_all_ten_families_and_determinism(self):
        self.assertEqual(set(EXAMPLES), set(foundation_geometry.FAMILIES))
        capabilities = geometry_authoring.capabilities()["foundation"]
        self.assertEqual(set(capabilities["families"]), set(EXAMPLES))
        for family, params in EXAMPLES.items():
            with self.subTest(family=family):
                data = envelope(family, params)
                original = copy.deepcopy(data)
                with patch.object(foundation_geometry, "make", side_effect=AssertionError("sampled corpus")):
                    response = geometry_authoring.execute(data)
                    self.assertEqual(response, geometry_authoring.execute(data))
                self.assertEqual(data, original)
                self.assertFalse(response["art_approved"])
                self.assertFalse(response["training_approved"])
                result = response["result"]
                p = result["program"]
                self.assertEqual(foundation_geometry.validate_program(family, p), p)
                self.assertEqual(result["program_sha256"],
                                 foundation_geometry.digest(foundation_geometry.canonical(p)))

    def test_explicit_curves_and_primitives(self):
        for family, expected in (
            ("point", [{"op":"moveTo","args":[.5,.5]}]),
            ("circle", [{"op":"arc","args":[.5,.5,.2,0,math.tau,False]}, {"op":"closePath","args":[]}]),
            ("ellipse", [{"op":"ellipse","args":[.5,.5,.3,.15,.4,0,math.tau,False]}, {"op":"closePath","args":[]}]),
            ("rectangle", [{"op":"rect","args":[.2,.3,.5,.4]}]),
            ("quadratic", [{"op":"moveTo","args":[.2,.5]}, {"op":"quadraticCurveTo","args":[.5,.2,.8,.5]}]),
            ("cubic", [{"op":"moveTo","args":[.2,.5]}, {"op":"bezierCurveTo","args":[.3,.2,.7,.8,.8,.5]}]),
        ):
            with self.subTest(family=family):
                self.assertEqual(foundation_authoring.solve(envelope(family,EXAMPLES[family])["source"])
                                 ["program"]["commands"], expected)

    def test_regular_polygon_geometry(self):
        result = geometry_authoring.execute(envelope("regular_polygon", EXAMPLES["regular_polygon"]))
        commands = result["result"]["program"]["commands"]
        pts = [c["args"] for c in commands[:-1]]
        self.assertEqual(len(pts), 6)
        for a,b in zip(pts, pts[1:]+pts[:1]):
            self.assertAlmostEqual(math.dist(a,[.5,.5]), .2)
            self.assertAlmostEqual(math.dist(a,b), .2)
        self.assertAlmostEqual(foundation_geometry.area(pts), 3*math.sqrt(3)*.2**2/2)

    def test_existing_canvas_transform_accepts_explicit_bezier(self):
        p = geometry_authoring.execute(envelope("cubic",EXAMPLES["cubic"]))["result"]["program"]
        result = geometry_authoring.execute({"schema":geometry_authoring.SCHEMA,"kernel":"canvas",
            "source":{"operation":"translate","source":p,"parameters":{"offset":[.05,.1]}}})
        args = result["result"]["program"]["commands"][1]["args"]
        for a,b in zip(args,[.35,.3,.75,.9,.85,.6]):
            self.assertAlmostEqual(a,b)

    def test_invalid_inputs_rejected(self):
        invalid = [
            ("circle",{"center":[.5,.5],"radius":-1}),
            ("circle",{"center":[.5,.5],"radius":.6}),
            ("circle",{"center":[.5,.5],"radius":True}),
            ("point",{"position":[float("nan"),.5]}),
            ("segment",{"start":[.2,.2],"end":[.2,.2]}),
            ("rectangle",{"origin":[.2,.2],"width":0,"height":.2}),
            ("triangle",{"vertices":[[.2,.2],[.4,.4],[.6,.6]]}),
            ("regular_polygon",{"center":[.5,.5],"radius":.2,"angle":0,"sides":4}),
            ("quadratic",{"control_points":[[.2,.2],[.3,.3],[.2,.2]]}),
            ("polyline",{"vertices":[[.1,.1],[.2,.2]]}),
            ("point",{"position":[.5,.5],"seed":42}),
            ("unknown",{}),
        ]
        for family, params in invalid:
            with self.subTest(family=family,params=params):
                with self.assertRaises(ValueError):
                    geometry_authoring.execute(envelope(family,params))

    def test_authenticated_api_without_library_writes(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"library"
            token = "foundation-authoring-test-token"
            client = panel.create_app(root, token).test_client()
            headers = {"Authorization":"Bearer "+token}
            url = "/api/v1/geometry-operation"
            data = envelope("circle",EXAMPLES["circle"])
            self.assertEqual(client.post(url,json=data).status_code,401)
            result = client.post(url,json=data,headers=headers)
            self.assertEqual(result.status_code,200)
            self.assertEqual(result.json,geometry_authoring.execute(data))
            caps = client.get("/api/v1/capabilities",headers=headers).json
            self.assertEqual(caps["geometry_authoring"]["foundation"],foundation_authoring.capabilities())
            self.assertEqual(client.post(url,json=envelope("circle",{"center":[.5,.5],"radius":-1}),
                                         headers=headers).status_code,400)
            self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
