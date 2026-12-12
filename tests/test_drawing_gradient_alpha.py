import base64
import io
import unittest
from PIL import Image
from a7_dataset import drawing_lab as dl, drawing_transform as tr

class GradientAlphaTests(unittest.TestCase):
    def scene(self, gradient, opacity=1):
        return {"schema":dl.SCHEMA,"width":96,"height":96,"layers":[
            {"id":"orb","kind":"ellipse","box":[8,8,80,80],"fill":"#ffffff","visible":True,
             "opacity":opacity,"gradient":gradient}]}

    def radial(self):
        return {"center":[48,48],"radius":24,"stops":[
            {"offset":0,"color":"#33aaff","alpha":1},{"offset":1,"color":"#33aaff","alpha":0}]}

    def image(self, scene):
        result=dl.preview({"scene":scene})
        return Image.open(io.BytesIO(base64.b64decode(result["image"]["png_base64"]))),result

    def test_radial_fade(self):
        im,result=self.image(self.scene(self.radial(),0.5))
        self.assertGreater(im.getpixel((48,48))[3],120)
        self.assertTrue(45<im.getpixel((60,48))[3]<80)
        self.assertEqual(im.getpixel((78,48))[3],0)
        self.assertIn("createRadialGradient(48, 48, 0, 48, 48, 24)",result["typescript"])
        self.assertIn("rgba(51, 170, 255, 0)",result["typescript"])

    def test_linear_alpha_and_old_format(self):
        g={"start":[16,48],"end":[80,48],"stops":[
            {"offset":0,"color":"#ffffff","alpha":0},{"offset":1,"color":"#ffffff"}]}
        im,result=self.image(self.scene(g))
        self.assertLess(im.getpixel((24,48))[3],im.getpixel((72,48))[3])
        self.assertIn("createLinearGradient",result["typescript"])
        del g["stops"][0]["alpha"]
        im,_=self.image(self.scene(g))
        self.assertEqual(im.getpixel((48,48))[3],255)

    def test_transform_and_validation(self):
        s=self.scene(self.radial())
        tr.apply(s,{"target":{"ids":["orb"]},"pivot":[48,48],"translation":[2,3],"rotation_deg":30,"scale":0.5})
        self.assertEqual(s["layers"][0]["gradient"]["center"],[50,51])
        self.assertEqual(s["layers"][0]["gradient"]["radius"],12)
        for field,value in (("radius",0),("radius",1025),("center",[0,0,0])):
            with self.assertRaises(ValueError):
                dl.validate(self.scene({**self.radial(),field:value}))
        g=self.radial()
        g["stops"][0]["alpha"]=1.5
        with self.assertRaises(ValueError):
            dl.validate(self.scene(g))
