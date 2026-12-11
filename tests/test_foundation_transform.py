import copy
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from a7_dataset import canvas_geometry as canvas
from a7_dataset import foundation_transform as affine
from a7_dataset import foundation_composition as comp
from a7_dataset import foundation_preview as raster
from a7_dataset import foundation_geometry as foundation
from a7_dataset import geometry_authoring
from test_foundation_composition import layer, recipe


def operation(op, params, current=None):
    return {"operation":op,"parameters":params,
            "current":list(affine.IDENTITY) if current is None else current}


class FoundationTransformTests(unittest.TestCase):
    def test_all_eight_operations_reuse_canvas_kernel(self):
        cases = {
            "translate":{"offset":[.1,.2]},
            "rotate":{"angle":math.pi/2,"pivot":[.5,.5]},
            "uniform_scale":{"scale":.5,"pivot":[.5,.5]},
            "anisotropic_scale":{"scale":[1.2,.6],"pivot":[.5,.5]},
            "reflect":{"axis_angle":math.pi/2,"pivot":[.5,.5]},
            "shear":{"shear_x":.3,"pivot":[.5,.5]},
            "compose":{"first":[1,0,0,1,.1,.2],"second":[2,0,0,2,0,0]},
            "inverse":{"matrix":[1,0,0,1,.1,.2]},
        }
        self.assertEqual(set(cases),set(canvas.AFFINE))
        current = [1,0,0,1,.05,-.05]
        for op, params in cases.items():
            with self.subTest(op=op):
                data = operation(op,params,current)
                before = copy.deepcopy(data)
                result = affine.solve(data)
                self.assertEqual(data,before)
                delta = canvas.matrix(op,params)
                self.assertEqual(result["operation_matrix"],delta)
                self.assertEqual(result["matrix"],canvas.compose(current,delta))

    def test_pivot_reflection_and_inverse(self):
        p=[.5,.5]
        m=affine.solve(operation("rotate",{"angle":math.pi/2,"pivot":p}))["matrix"]
        for a,b in zip(canvas.apply(m,[.7,.5]),[.5,.7]):
            self.assertAlmostEqual(a,b)
        reflected=affine.solve(operation("reflect",{"axis_angle":math.pi/2,"pivot":p}))["matrix"]
        self.assertAlmostEqual(canvas.determinant(reflected),-1)
        for a,b in zip(canvas.apply(reflected,[.7,.5]),[.3,.5]):
            self.assertAlmostEqual(a,b)
        undo=affine.solve(operation("inverse",{"matrix":m},m))["matrix"]
        for a,b in zip(undo,affine.IDENTITY):
            self.assertAlmostEqual(a,b)

    def test_legacy_identity_pixels_all_families(self):
        for family in foundation.FAMILIES:
            with self.subTest(family=family):
                part=layer("a",family)
                legacy=comp.rasterize(recipe(part)).tobytes()
                explicit=comp.rasterize(recipe(dict(part,transform=list(affine.IDENTITY)))).tobytes()
                self.assertEqual(legacy,explicit)

    def test_circle_anisotropic_scale_changes_support_not_program(self):
        part=layer("a","circle")
        original=copy.deepcopy(part["program"])
        before=comp.rasterize(recipe(part)).getchannel("A").getbbox()
        part["transform"]=affine.solve(operation("anisotropic_scale",
            {"scale":[1.5,.5],"pivot":[.5,.5]}))["matrix"]
        data=recipe(part)
        after=comp.rasterize(data).getchannel("A").getbbox()
        self.assertGreater(after[2]-after[0],before[2]-before[0])
        self.assertLess(after[3]-after[1],before[3]-before[1])
        self.assertEqual(part["program"],original)
        result=comp.preview(data)
        self.assertEqual(result["recipe"],data)
        self.assertEqual(result["layers"][0]["program_sha256"],
                         foundation.digest(foundation.canonical(original)))

    def test_transformed_bezier_control_points_before_tessellation(self):
        part=layer("a","cubic")
        m=[1,.2,.3,1,-.1,0]
        commands=part["program"]["commands"]
        a=raster._path("cubic",commands,384,m)
        transformed=canvas.transform_program(m,part["program"])
        b=raster._path("cubic",transformed["commands"],384)
        self.assertEqual(a,b)

    def test_offset_after_matrix_and_stroke_fixed(self):
        part=layer("a","point")
        part["transform"]=[2,0,0,2,-.75,-.5]
        part["offset"]=[.25,0]
        image=comp.rasterize(recipe(part,ss=1))
        self.assertGreater(image.getpixel((48,48))[3],0)
        self.assertEqual(image.getpixel((24,48))[3],0)
        self.assertEqual(image.getchannel("A").getbbox(),
                         comp.rasterize(recipe(layer("a","point"),ss=1)).getchannel("A").getbbox())

    def test_invalid_matrix_even_hidden_layer(self):
        part=layer("a")
        for m in ([1,0,0,0,0,0],[1,0,0,1,float("inf"),0],
                  [65,0,0,1,0,0],[True,0,0,1,0,0],[],None):
            with self.subTest(m=m):
                with self.assertRaises(ValueError):
                    comp.validate(recipe(dict(part,visible=False,transform=m)))
        with self.assertRaises(ValueError):
            affine.solve(operation("uniform_scale",{"scale":0,"pivot":[.5,.5]}))

    def test_authenticated_kernel_and_recipe(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-transform-test-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            body={"schema":geometry_authoring.SCHEMA,"kernel":"layer_transform",
                  "source":operation("rotate",{"angle":.2,"pivot":[.5,.5]})}
            url="/api/v1/geometry-operation"
            self.assertEqual(client.post(url,json=body).status_code,401)
            response=client.post(url,json=body,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json,geometry_authoring.execute(body))
            part=layer("a","ellipse")
            part["transform"]=response.json["result"]["matrix"]
            self.assertEqual(client.post("/api/v1/foundation-composition-preview",
                             json=recipe(part,size=32),headers=headers).status_code,200)
            self.assertFalse(root.exists())


if __name__=="__main__":
    unittest.main()
