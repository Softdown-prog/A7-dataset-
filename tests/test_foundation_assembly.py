"""Multi-solid assembly with explicit depth and shared camera."""
import base64
import copy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from a7_dataset import foundation_assembly as assembly
from a7_dataset import foundation_geometry as geometry
from a7_dataset.volume_engine.volumetric import mesh, render
from test_foundation_extrusion import source
from test_region_extrusion import request as region_request
from test_boolean_extrusion import request as boolean_request


def scene():
    camera=source()["camera"]
    entries=[]
    for ident,depth,data in (("base",-.3,source()),("ring",.2,region_request()),
                             ("curved",.6,boolean_request(resolution=16))):
        data=copy.deepcopy(data)
        data.pop("camera")
        entries.append({"id":ident,"depth_center":depth,"source":data})
    entries[1]["source"]["color"]=[20,160,50]
    entries[2]["source"]["color"]=[190,80,20]
    return {"contract":assembly.CONTRACT,"camera":camera,"parts":entries}


class FoundationAssemblyTests(unittest.TestCase):
    def test_mixed_parts_material_depth_and_receipt(self):
        data=scene()
        original=copy.deepcopy(data)
        result=assembly.solve(data)
        self.assertEqual(data,original)
        self.assertEqual(result,assembly.solve(original))
        recipe=result["recipe"]
        self.assertEqual([p["kind"] for p in recipe["parts"]],
                         ["polygonSolid","regionPrism","booleanPrism"])
        self.assertEqual(list(recipe["materials"].values()),
                         [p["source"]["color"] for p in data["parts"]])
        triangles=mesh(recipe)
        for entry in data["parts"]:
            ys=[v[1] for ident,_,face in triangles if ident==entry["id"] for v in face]
            self.assertAlmostEqual(min(ys),entry["depth_center"]-entry["source"]["thickness"]/2)
            self.assertAlmostEqual(max(ys),entry["depth_center"]+entry["source"]["thickness"]/2)
        m=result["metrics"]
        self.assertEqual(m["triangles"],len(triangles))
        self.assertEqual(m["part_count"],3)
        self.assertFalse(m["volume_union"])
        self.assertFalse(m["collision_validation"])
        self.assertEqual(result["recipe_sha256"],geometry.digest(geometry.canonical(recipe)))

    def test_overlap_not_reported_as_union(self):
        data=scene()
        first=data["parts"][0]
        second=copy.deepcopy(first)
        second["id"]="duplicate_solid"
        data["parts"]=[first,second]
        r=assembly.solve(data)
        self.assertAlmostEqual(r["metrics"]["sum_part_volumes"],2*r["parts"][0]["metrics"]["volume"])
        self.assertFalse(r["metrics"]["volume_union"])

    def test_four_shared_native_projections(self):
        data={"source":scene(),"size":48,"supersample":1}
        r=assembly.preview(data)
        recipe=r["assembly"]["recipe"]
        triangles=mesh(recipe)
        raw=base64.b64decode(r["atlas"]["base64"],validate=True)
        self.assertEqual(geometry.digest(raw),r["atlas"]["sha256"])
        with Image.open(BytesIO(raw)) as image:
            self.assertEqual(image.size,(96,96))
            for view in r["views"]:
                x,y,w,h=view["rect"]
                tile=image.crop((x,y,x+w,y+h))
                with render(recipe,triangles,view["direction"],48) as expected:
                    self.assertEqual(tile.tobytes(),expected.tobytes())
        self.assertFalse(r["art_approved"])
        self.assertFalse(r["training_approved"])

    def test_invalid_requests_preflight(self):
        mutations=[
            lambda d:d.update(parts=[]),
            lambda d:d["parts"][1].update(id=d["parts"][0]["id"]),
            lambda d:d["parts"][0].update(id="invalid-id"),
            lambda d:d["parts"][0].update(depth_center=20),
            lambda d:d["parts"][0]["source"].update(camera=d["camera"]),
            lambda d:d["parts"][0]["source"].update(mesh_resolution=32),
            lambda d:d["parts"][2]["source"].update(mesh_resolution=17),
        ]
        for mutate in mutations:
            data=scene()
            mutate(data)
            with self.assertRaises(ValueError):
                assembly.solve(data)

    def test_aggregate_budget_before_extruding(self):
        from unittest.mock import patch
        data=scene()
        part=data["parts"][2]
        part["source"]["mesh_resolution"]=128
        second=copy.deepcopy(part)
        second["id"]="other"
        data["parts"]=[part,second]
        with patch.object(assembly.extrusion,"solve",side_effect=AssertionError("too late")):
            with self.assertRaisesRegex(ValueError,"budget"):
                assembly.solve(data)

    def test_authenticated_preview(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-assembly-test-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            data={"source":scene(),"size":32,"supersample":1}
            url="/api/v1/foundation-assembly-preview"
            self.assertEqual(client.post(url,json=data).status_code,401)
            response=client.post(url,json=data,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json,assembly.preview(data))
            self.assertEqual(client.get("/api/v1/capabilities",headers=headers).json["foundation_assembly"],
                             assembly.capabilities())
            self.assertFalse(root.exists())
