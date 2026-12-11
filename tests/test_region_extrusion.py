"""Exact rectangular cutouts: closed cap topology, holes and native preview."""
import copy
import unittest

from a7_dataset import foundation_authoring, foundation_extrusion as extrusion
from a7_dataset import foundation_extrusion_preview as preview
from a7_dataset.volume_engine.volumetric import mesh, render
from a7_dataset.volume_engine.volume_region_prism import region_prism
from test_foundation_extrusion import source


def request(op="difference",b=None):
    data=source()
    data["program"]=foundation_authoring.solve({"family":"rectangle","parameters":
        {"origin":[.2,.2],"width":.6,"height":.6}})["program"]
    data["region"]={"operation":op,"b_rect_grid":b if b is not None else [400,400,600,600]}
    return data


class RegionExtrusionTests(unittest.TestCase):
    def test_through_hole_and_closed_topology(self):
        data=request()
        original=copy.deepcopy(data)
        result=extrusion.solve(data)
        self.assertEqual(data,original)
        self.assertEqual(result,extrusion.solve(data))
        m=result["metrics"]
        self.assertAlmostEqual(m["section_area"],.32)
        self.assertAlmostEqual(m["volume"],.064)
        self.assertEqual(m["vertices"]-m["edges"]+m["triangles"],0)
        self.assertTrue(m["closed_edge_incidence"])
        recipe=result["recipe"]
        self.assertEqual(recipe["parts"][0]["kind"],"regionPrism")
        image=render(recipe,mesh(recipe),"south",100)
        self.assertEqual(image.getpixel((50,50))[3],0)
        self.assertGreater(image.getchannel("A").getbbox()[2],50)

    def test_all_operations_and_disjoint_components(self):
        for op,expected in (("union",.36),("intersection",.04),
                            ("difference",.32),("xor",.32)):
            with self.subTest(op=op):
                self.assertAlmostEqual(extrusion.solve(request(op))["metrics"]["section_area"],expected)
        m=extrusion.solve(request("union",[850,850,950,950]))["metrics"]
        self.assertEqual(m["vertices"]-m["edges"]+m["triangles"],4)
        self.assertAlmostEqual(m["section_area"],.37)

    def test_reflection_affine_area_and_consistent_winding(self):
        data=request()
        data["transform"]=[-2,0,.2,.5,1,0]
        r=extrusion.solve(data)
        self.assertAlmostEqual(r["metrics"]["section_area"],.32)
        p=r["recipe"]["parts"][0]
        vertices,faces=region_prism(p["cellsGrid"],p["canvasTransform"],p["canvasOffset"],p["thickness"])
        # Signed enclosed volume, positive for outward-oriented triangles.
        from a7_dataset.volume_engine.volume_geometry import cross
        signed=sum(sum(x*y for x,y in zip(vertices[a],cross(vertices[b],vertices[c])))
                   for a,b,c in faces)/6
        self.assertAlmostEqual(signed,.064)

    def test_reject_empty_point_touch_and_nonconforming_partition(self):
        for data in (request("difference",[100,100,900,900]),
                     request("union",[800,800,900,900])):
            with self.assertRaises(ValueError):
                extrusion.solve(data)
        for cells in ([[100,100,500,500],[200,200,400,400]],
                      [[100,100,300,300],[100,100,300,300]]):
            with self.assertRaises(ValueError):
                region_prism(cells,[1,0,0,1,0,0],[0,0],.2)

    def test_existing_preview_accepts_region_without_changing_request(self):
        data={"source":request(),"size":64,"supersample":1}
        r=preview.preview(data)
        self.assertEqual(r["request"],data)
        self.assertEqual(len(r["views"]),4)
        self.assertTrue(all(v["alpha_bbox"] is not None for v in r["views"]))
        self.assertFalse(r["art_approved"])
        self.assertFalse(r["runtime_promotion"])


    def test_authenticated_region_preview_and_replay(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="region-extrusion-preview-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            caps=client.get("/api/v1/capabilities",headers=headers).json
            geo=caps["geometry_authoring"]["foundation_extrusion"]
            self.assertTrue(geo["supportsExactRectangularRegions"])
            self.assertIn("region",geo["optionalSourceFields"])
            self.assertFalse(geo["supportsBooleanRegions"])
            data={"source":request(),"size":48,"supersample":1}
            url="/api/v1/foundation-extrusion-preview"
            self.assertEqual(client.post(url,json=data).status_code,401)
            result=client.post(url,json=data,headers=headers)
            self.assertEqual(result.status_code,200)
            receipt=result.json
            self.assertEqual(receipt["request"],data)
            self.assertEqual(receipt["extrusion"]["recipe"]["parts"][0]["kind"],"regionPrism")
            self.assertEqual(client.post(url,json=receipt["request"],headers=headers).json,receipt)
            self.assertFalse(receipt["art_approved"])
            self.assertFalse(receipt["training_approved"])
            data["source"]=request("difference",[100,100,900,900])
            self.assertEqual(client.post(url,json=data,headers=headers).status_code,400)
            self.assertFalse(root.exists())
