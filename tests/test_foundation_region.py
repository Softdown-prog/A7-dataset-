"""Region geometry, boundary cancellation, and composition integration."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from a7_dataset import foundation_authoring, foundation_composition as comp
from a7_dataset import foundation_region as reg, region_geometry as kernel
from test_foundation_composition import layer, recipe


def region_layer(op="difference", b=None):
    part=layer("region")
    part["program"]=foundation_authoring.solve({"family":"rectangle","parameters":
        {"origin":[.2,.2],"width":.6,"height":.6}})["program"]
    part["region"]={"operation":op,"b_rect_grid":[400,400,600,600] if b is None else b}
    return part


class FoundationRegionTests(unittest.TestCase):
    def test_exact_partition_all_four_operations(self):
        a=[200,200,800,800]
        b=[400,400,900,900]
        expected={"union":450000,"intersection":160000,"difference":200000,"xor":290000}
        for op in kernel.BOOL:
            with self.subTest(op=op):
                part=region_layer(op,b)
                result=reg.resolve(part)
                self.assertEqual(result,kernel.region(op,a,b))
                self.assertEqual(sum(kernel.area(c) for c in result["cells_grid"]),expected[op])

    def test_hole_and_outline_without_internal_seams(self):
        part=region_layer()
        part["style"]={"fill":[255,0,0,255],"stroke":[0,0,255,255],"stroke_width":2}
        img=comp.rasterize(recipe(part,size=100,ss=4))
        self.assertEqual(img.getpixel((50,50)),(0,0,0,0))
        self.assertEqual(img.getpixel((40,30)),(255,0,0,255))
        self.assertEqual(img.getpixel((30,60)),(255,0,0,255))
        self.assertGreater(img.getpixel((40,50))[2],0)
        self.assertGreater(img.getpixel((20,30))[2],0)
        edges=reg.boundary_edges(reg.resolve(part)["cells_grid"])
        self.assertTrue(all((a[0]==b[0] and a[0] in (200,400,600,800)) or
                            (a[1]==b[1] and a[1] in (200,400,600,800)) for a,b in edges))
        self.assertEqual(sum(abs(a[0]-b[0])+abs(a[1]-b[1]) for a,b in edges),3200)

    def test_empty_region_and_disjoint_components(self):
        empty=region_layer("difference",[100,100,900,900])
        self.assertIsNone(comp.preview(recipe(empty))["alpha_bbox"])
        union=region_layer("union",[850,850,950,950])
        img=comp.rasterize(recipe(union,size=100))
        self.assertEqual(img.getpixel((50,50))[3],255)
        self.assertEqual(img.getpixel((90,90))[3],255)
        self.assertEqual(img.getpixel((83,83))[3],0)

    def test_transform_after_boolean_and_offset(self):
        part=region_layer()
        part["transform"]=[.5,0,0,.5,0,0]
        part["offset"]=[.25,.25]
        img=comp.rasterize(recipe(part,size=100))
        self.assertEqual(img.getpixel((50,50))[3],0)
        self.assertEqual(img.getpixel((37,37))[3],255)
        self.assertEqual(img.getpixel((25,25))[3],0)

    def test_region_hole_preserves_lower_layer(self):
        top=region_layer()
        bottom=layer("bottom",fill=(0,255,0,255))
        img=comp.rasterize(recipe(bottom,top,size=100))
        self.assertEqual(img.getpixel((50,50)),(0,255,0,255))
        self.assertEqual(img.getpixel((30,40)),(255,0,0,255))

    def test_invalid_regions_even_hidden(self):
        valid=region_layer()
        invalid=[dict(valid,region={"operation":"bad","b_rect_grid":[1,1,2,2]}),
                 dict(valid,region={"operation":"union","b_rect_grid":[1,1,1,2]}),
                 dict(valid,region={"operation":"union","b_rect_grid":[0,0,1001,2]}),
                 dict(valid,region=None),
                 dict(layer("circle","circle"),region=valid["region"])]
        offgrid=copy.deepcopy(valid)
        offgrid["program"]["commands"][0]["args"][0]=.2005
        invalid.append(offgrid)
        for part in invalid:
            with self.subTest(part=part):
                with self.assertRaises(ValueError):
                    comp.validate(recipe(dict(part,visible=False)))

    def test_recipe_hash_and_no_mutation(self):
        data=recipe(region_layer())
        original=copy.deepcopy(data)
        result=comp.preview(data)
        self.assertEqual(data,original)
        self.assertEqual(result,comp.preview(original))
        self.assertEqual(result["recipe"],original)
        self.assertFalse(result["art_approved"])
        self.assertFalse(result["training_approved"])

    def test_authenticated_preview_and_capability(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-region-test-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            data=recipe(region_layer(),size=32)
            url="/api/v1/foundation-composition-preview"
            self.assertEqual(client.post(url,json=data).status_code,401)
            response=client.post(url,json=data,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json,comp.preview(data))
            cap=client.get("/api/v1/capabilities",headers=headers).json["foundation_composition"]
            self.assertEqual(cap["region"],reg.capabilities())
            self.assertFalse(root.exists())


class FoundationRegionInspectionTests(unittest.TestCase):
    def test_inspection_matches_render_geometry_without_mutation(self):
        from a7_dataset import geometry_authoring
        part=region_layer()
        body={"schema":geometry_authoring.SCHEMA,"kernel":"layer_region",
              "source":{"program":part["program"],"region":part["region"]}}
        original=copy.deepcopy(body)
        result=geometry_authoring.execute(body)
        self.assertEqual(body,original)
        self.assertEqual(result["result"]["cells_grid"],reg.resolve(part)["cells_grid"])
        self.assertEqual(result["result"]["area_grid2"],320000)
        self.assertEqual(result["result"]["a_rect_grid"],[200,200,800,800])
        self.assertFalse(result["art_approved"])
        self.assertFalse(result["training_approved"])

    def test_authenticated_inspection_and_off_grid_rejection(self):
        from a7_dataset import panel, geometry_authoring
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-region-inspection-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            part=region_layer()
            body={"schema":geometry_authoring.SCHEMA,"kernel":"layer_region",
                  "source":{"program":part["program"],"region":part["region"]}}
            url="/api/v1/geometry-operation"
            self.assertEqual(client.post(url,json=body).status_code,401)
            response=client.post(url,json=body,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json,geometry_authoring.execute(body))
            body["source"]["program"]["commands"][0]["args"][0]=.2005
            self.assertEqual(client.post(url,json=body,headers=headers).status_code,400)
            self.assertFalse(root.exists())
