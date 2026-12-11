import base64
import copy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from a7_dataset import foundation_authoring, foundation_geometry, foundation_preview
from test_foundation_authoring import EXAMPLES


def request(family, size=96, supersample=4):
    program = foundation_authoring.solve({"family":family,"parameters":EXAMPLES[family]})["program"]
    style = {"fill":None if family in foundation_preview.OPEN else [65,140,210,255],
             "stroke":[210,80,45,255],"stroke_width":2}
    return {"family":family,"program":program,"size":size,"style":style,"supersample":supersample}


def read_image(result):
    raw = base64.b64decode(result["image"]["png_base64"],validate=True)
    if foundation_geometry.digest(raw)!=result["image"]["sha256"] or len(raw)!=result["image"]["bytes"]:
        raise AssertionError("PNG integrity mismatch")
    with Image.open(BytesIO(raw)) as image:
        return image.copy()


class FoundationPreviewTests(unittest.TestCase):
    def test_all_families_real_png_deterministic_and_unchanged_program(self):
        for family in foundation_geometry.FAMILIES:
            with self.subTest(family=family):
                data=request(family)
                original=copy.deepcopy(data)
                result=foundation_preview.preview(data)
                self.assertEqual(result,foundation_preview.preview(data))
                self.assertEqual(data,original)
                self.assertEqual(result["program"],data["program"])
                self.assertFalse(result["art_approved"])
                self.assertFalse(result["training_approved"])
                image=read_image(result)
                self.assertEqual((image.mode,image.size),("RGBA",(96,96)))
                self.assertIsNotNone(image.getbbox())
                self.assertEqual(image.getpixel((0,0)),(0,0,0,0))

    def test_fill_stroke_and_antialiasing(self):
        data=request("circle")
        image=read_image(foundation_preview.preview(data))
        self.assertEqual(image.getpixel((48,48)),(65,140,210,255))
        self.assertTrue(any(0<a<255 for a in image.getchannel("A").getdata()))
        data["style"]["fill"]=None
        outline=read_image(foundation_preview.preview(data))
        self.assertEqual(outline.getpixel((48,48))[3],0)
        self.assertIsNotNone(outline.getbbox())
        data["supersample"]=1
        native=read_image(foundation_preview.preview(data))
        self.assertTrue(set(native.getchannel("A").getdata())<={0,255})

    def test_translucent_stroke_composited_once(self):
        data=request("rectangle",supersample=1)
        data["style"]={"fill":None,"stroke":[100,40,200,128],"stroke_width":4}
        image=read_image(foundation_preview.preview(data))
        self.assertEqual(image.getchannel("A").getextrema(),(0,128))

    def test_point_marker_and_rotated_ellipse(self):
        point=read_image(foundation_preview.preview(request("point")))
        self.assertGreater(point.getpixel((48,48))[3],0)
        data=request("ellipse")
        tilted=read_image(foundation_preview.preview(data))
        data["program"]["commands"][0]["args"][4]=0
        level=read_image(foundation_preview.preview(data))
        self.assertNotEqual(tilted.tobytes(),level.tobytes())

    def test_invalid_requests(self):
        data=request("circle")
        invalid=[dict(data,size=True),dict(data,size=1025),dict(data,supersample=3),
                 dict(data,output="/tmp/elsewhere"),dict(data,style={"fill":[0,0,0,0],"stroke":None,"stroke_width":0}),
                 dict(data,style={"fill":None,"stroke":None,"stroke_width":0}),
                 dict(data,style={"fill":[0,0,0,255],"stroke":None,"stroke_width":2}),
                 dict(request("segment"),style={"fill":[0,0,0,255],"stroke":None,"stroke_width":0}),
                 dict(data,program={"schema":"bad","coordinates":"normalized_xy_y_down","commands":[]})]
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    foundation_preview.preview(value)

    def test_authenticated_route_and_isolation(self):
        from a7_dataset import panel
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"library"
            token="foundation-preview-test-token"
            client=panel.create_app(root,token).test_client()
            headers={"Authorization":"Bearer "+token}
            data=request("cubic",32,2)
            url="/api/v1/foundation-preview"
            self.assertEqual(client.post(url,json=data).status_code,401)
            res=client.post(url,json=data,headers=headers)
            self.assertEqual(res.status_code,200)
            self.assertEqual(res.json,foundation_preview.preview(data))
            caps=client.get("/api/v1/capabilities",headers=headers).json
            self.assertEqual(caps["foundation_preview"],foundation_preview.capabilities())
            self.assertEqual(client.post(url,json=dict(data,size=0),headers=headers).status_code,400)
            self.assertFalse(root.exists())


if __name__=="__main__":
    unittest.main()
