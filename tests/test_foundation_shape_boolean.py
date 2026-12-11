"""Closed-shape sampled booleans: analytic coverage and layer integration."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from a7_dataset import foundation_authoring, foundation_composition as comp
from a7_dataset import foundation_shape_boolean as boolean
from test_foundation_composition import layer, recipe


def shape(family,parameters):
    return foundation_authoring.solve({"family":family,"parameters":parameters})["program"]


def pair(op="difference"):
    p=layer("base","circle")
    p["program"]=shape("circle",{"center":[.5,.5],"radius":.35})
    p["shape_boolean"]={"operation":op,"operand":{"family":"ellipse",
        "program":shape("ellipse",{"center":[.5,.5],"radii":[.2,.12],"angle":.3})}}
    return p


class FoundationShapeBooleanTests(unittest.TestCase):
    def test_four_operations_and_hole(self):
        for op,center,outer in (("union",255,255),("intersection",255,0),
                               ("difference",0,255),("xor",0,255)):
            with self.subTest(op=op):
                img=comp.rasterize(recipe(pair(op),size=100))
                self.assertEqual(img.getpixel((50,50))[3],center)
                self.assertEqual(img.getpixel((50,78))[3],outer)
                self.assertEqual(img.getpixel((0,0))[3],0)

    def test_identical_operands_and_disjoint(self):
        p=pair()
        p["shape_boolean"]["operand"]={"family":"circle","program":copy.deepcopy(p["program"])}
        for op in ("difference","xor"):
            p["shape_boolean"]["operation"]=op
            self.assertIsNone(comp.preview(recipe(p))["alpha_bbox"])
        p["shape_boolean"]["operation"]="intersection"
        p["program"]=shape("circle",{"center":[.25,.25],"radius":.1})
        p["shape_boolean"]["operand"]["program"]=shape("circle",{"center":[.75,.75],"radius":.1})
        self.assertIsNone(comp.preview(recipe(p))["alpha_bbox"])

    def test_outline_only_result_and_no_internal_seam(self):
        p=pair("union")
        p["style"]={"fill":[255,0,0,255],"stroke":[0,0,255,255],"stroke_width":3}
        img=comp.rasterize(recipe(p,size=100))
        self.assertEqual(img.getpixel((50,50)),(255,0,0,255))
        self.assertEqual(img.getpixel((50,63)),(255,0,0,255))
        self.assertGreater(img.getpixel((50,85))[2],0)
        p["shape_boolean"]["operation"]="difference"
        img=comp.rasterize(recipe(p,size=100))
        self.assertEqual(img.getpixel((50,50))[3],0)
        self.assertGreater(max(img.getpixel((50,y))[2] for y in range(60,66)),0)

    def test_clipping_does_not_add_canvas_border(self):
        p=pair("union")
        p["transform"]=[3,0,0,3,-1,-1]
        p["style"]={"fill":[255,0,0,255],"stroke":[0,0,255,255],"stroke_width":2}
        img=comp.rasterize(recipe(p,size=100,ss=2))
        self.assertEqual(img.getpixel((0,50)),(255,0,0,255))

    def test_transform_and_preserved_program_and_hash(self):
        p=pair("difference")
        p["transform"]=[.5,0,0,.5,0,0]
        p["offset"]=[.25,.25]
        data=recipe(p,size=100)
        original=copy.deepcopy(data)
        result=comp.preview(data)
        self.assertEqual(data,original)
        self.assertEqual(result,comp.preview(original))
        self.assertFalse(result["art_approved"])
        img=comp.rasterize(data)
        self.assertEqual(img.getpixel((50,50))[3],0)
        self.assertEqual(img.getpixel((50,65))[3],255)
        self.assertEqual(img.getpixel((50,80))[3],0)

    def test_closed_families_and_rejection(self):
        from test_foundation_authoring import EXAMPLES
        for family in boolean.FAMILIES:
            p=layer("a",family)
            p["shape_boolean"]={"operation":"union","operand":{
                "family":family,"program":shape(family,EXAMPLES[family])}}
            self.assertIsNotNone(comp.preview(recipe(p))["alpha_bbox"])
        p=pair()
        bad=[dict(p,shape_boolean=None),dict(p,shape_boolean={"operation":"unknown","operand":p["shape_boolean"]["operand"]}),
             dict(p,shape_boolean={"operation":"union","operand":{"family":"segment","program":layer("s","segment")["program"]}}),
             dict(layer("s","segment"),shape_boolean=p["shape_boolean"])]
        for item in bad:
            with self.subTest(item=item):
                with self.assertRaises(ValueError):
                    comp.validate(recipe(dict(item,visible=False)))
        r=layer("r")
        r["region"]={"operation":"union","b_rect_grid":[100,100,300,300]}
        r["shape_boolean"]=p["shape_boolean"]
        with self.assertRaises(ValueError):
            comp.validate(recipe(r))

    def test_authenticated_preview(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-shape-boolean-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            data=recipe(pair(),size=32,ss=2)
            url="/api/v1/foundation-composition-preview"
            self.assertEqual(client.post(url,json=data).status_code,401)
            response=client.post(url,json=data,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json,comp.preview(data))
            cap=client.get("/api/v1/capabilities",headers=headers).json["foundation_composition"]
            self.assertEqual(cap["shape_boolean"],boolean.capabilities())
            self.assertFalse(root.exists())


class FoundationShapeBooleanInspectionTests(unittest.TestCase):
    def test_validate_both_operands_without_raster_or_mutation(self):
        from unittest.mock import patch
        from a7_dataset import geometry_authoring, foundation_geometry
        p=pair()
        body={"schema":geometry_authoring.SCHEMA,"kernel":"layer_shape_boolean",
              "source":{key:p[key] for key in ("family","program","shape_boolean")}}
        original=copy.deepcopy(body)
        with patch.object(boolean,"_coverage",side_effect=AssertionError("unexpected raster")):
            result=geometry_authoring.execute(body)
        self.assertEqual(body,original)
        self.assertEqual(result["result"]["shape_boolean"],p["shape_boolean"])
        self.assertEqual(result["result"]["program_sha256"],
                         foundation_geometry.digest(foundation_geometry.canonical(p["program"])))
        self.assertFalse(result["art_approved"])
        self.assertFalse(result["training_approved"])

    def test_authenticated_inspection_and_invalid_base(self):
        from a7_dataset import panel, geometry_authoring
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-boolean-inspection-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            p=pair()
            body={"schema":geometry_authoring.SCHEMA,"kernel":"layer_shape_boolean",
                  "source":{key:p[key] for key in ("family","program","shape_boolean")}}
            url="/api/v1/geometry-operation"
            self.assertEqual(client.post(url,json=body).status_code,401)
            response=client.post(url,json=body,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json,geometry_authoring.execute(body))
            body["source"]["program"]["commands"][0]["args"][2]=-1
            self.assertEqual(client.post(url,json=body,headers=headers).status_code,400)
            self.assertFalse(root.exists())
