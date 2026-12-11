"""Composition preserves independent programs, order and alpha."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from a7_dataset import foundation_authoring, foundation_composition as comp, foundation_preview as raster
from a7_dataset import foundation_geometry as foundation
from test_foundation_authoring import EXAMPLES
from test_foundation_preview import read_image


def layer(ident, family="rectangle", fill=(255,0,0,255)):
    p = foundation_authoring.solve({"family":family,"parameters":EXAMPLES[family]})["program"]
    return {"id":ident,"family":family,"program":p,
            "style":{"fill":list(fill) if family not in raster.OPEN else None,
                     "stroke":list(fill) if family in raster.OPEN else None,
                     "stroke_width":2 if family in raster.OPEN else 0},
            "opacity":1,"offset":[0,0],"visible":True}


def recipe(*layers, ss=4, size=96):
    return {"schema":comp.SCHEMA,"size":size,"supersample":ss,"layers":list(layers)}


class FoundationCompositionTests(unittest.TestCase):
    def test_single_layer_matches_original_renderer_all_families(self):
        for family in foundation.FAMILIES:
            for ss in (1,2,4):
                with self.subTest(family=family,ss=ss):
                    part=layer("a",family)
                    expected=raster.rasterize(family,part["program"],96,part["style"],ss)
                    actual=comp.rasterize(recipe(part,ss=ss))
                    self.assertEqual(actual.tobytes(),expected.tobytes())

    def test_order_and_layer_opacity(self):
        bottom=layer("red")
        top=layer("blue",fill=(0,0,255,255))
        top["opacity"]=.5
        a=comp.rasterize(recipe(bottom,top))
        b=comp.rasterize(recipe(top,bottom))
        self.assertEqual(a.getpixel((48,48)),(127,0,128,255))
        self.assertEqual(b.getpixel((48,48)),(255,0,0,255))
        self.assertEqual(a.getpixel((0,0)),(0,0,0,0))

    def test_offset_and_clipping(self):
        part=layer("circle","circle")
        before=comp.rasterize(recipe(part)).getchannel("A").getbbox()
        part["offset"]=[.25,0]
        after=comp.rasterize(recipe(part)).getchannel("A").getbbox()
        self.assertEqual(after,tuple(v+(24 if i%2==0 else 0) for i,v in enumerate(before)))
        part["offset"]=[1,0]
        self.assertIsNone(comp.preview(recipe(part))["alpha_bbox"])

    def test_visibility_and_whole_layer_opacity(self):
        part=layer("a")
        part["style"]["stroke"]=[0,0,255,255]
        part["style"]["stroke_width"]=4
        part["opacity"]=.5
        image=comp.rasterize(recipe(part,ss=1))
        self.assertEqual(image.getchannel("A").getextrema(),(0,128))
        part["visible"]=False
        self.assertIsNone(comp.preview(recipe(part))["alpha_bbox"])
        part["visible"]=True
        part["opacity"]=0
        self.assertIsNone(comp.preview(recipe(part))["alpha_bbox"])

    def test_shared_sampling_before_downsample(self):
        a=layer("a","circle")
        b=layer("b","ellipse",fill=(0,50,220,180))
        b["offset"]=[.05,.1]
        b["opacity"]=.75
        raw=Image.new("RGBA",(384,384))
        for part in (a,b):
            image=raster._rasterize_supersampled(part["family"],part["program"],96,part["style"],4,
                                                tuple(part["offset"]))
            image.putalpha(image.getchannel("A").point([round(i*part["opacity"]) for i in range(256)]))
            raw.alpha_composite(image)
        expected=raw.resize((96,96),Image.Resampling.BOX)
        self.assertEqual(comp.rasterize(recipe(a,b)).tobytes(),expected.tobytes())

    def test_recipe_and_png_integrity_and_determinism(self):
        data=recipe(layer("body"),layer("gem","circle",fill=(0,160,250,180)))
        original=copy.deepcopy(data)
        result=comp.preview(data)
        self.assertEqual(result,comp.preview(data))
        self.assertEqual(data,original)
        self.assertEqual(result["recipe"],original)
        self.assertEqual(result["recipe_sha256"],foundation.digest(foundation.canonical(original)))
        self.assertEqual([x["id"] for x in result["layers"]],["body","gem"])
        self.assertEqual(result["layers"][0]["program_sha256"],
                         foundation.digest(foundation.canonical(original["layers"][0]["program"])))
        self.assertEqual(read_image(result).size,(96,96))
        for flag in ("art_approved","training_approved","runtime_promotion"):
            self.assertFalse(result[flag])

    def test_invalid_recipes_even_hidden_layers(self):
        part=layer("a")
        bad=[recipe(),recipe(part,part),dict(recipe(part),size=True),
             dict(recipe(part),supersample=3),dict(recipe(part),output="/tmp/path"),
             recipe(dict(part,id="../escape")),recipe(dict(part,opacity=True)),
             recipe(dict(part,opacity=1.1)),recipe(dict(part,offset=[2,0])),
             recipe(dict(part,visible=1)),recipe(dict(part,visible=False,program={}))]
        for data in bad:
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    comp.preview(data)

    def test_authenticated_api_without_library_writes(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-composition-test-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            data=recipe(layer("a"),size=32,ss=2)
            url="/api/v1/foundation-composition-preview"
            self.assertEqual(client.post(url,json=data).status_code,401)
            response=client.post(url,json=data,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json,comp.preview(data))
            caps=client.get("/api/v1/capabilities",headers=headers).json
            self.assertEqual(caps["foundation_composition"],comp.capabilities())
            self.assertEqual(client.post(url,json=recipe(),headers=headers).status_code,400)
            self.assertFalse(root.exists())


if __name__=="__main__":
    unittest.main()
