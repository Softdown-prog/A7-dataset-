"""Compare bounded gradient compositing to the legacy full-canvas path."""
import base64
import io
import random
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from a7_dataset import drawing_lab as dl, drawing_effect_animation as temporal


def reference(scene):
    scale=3
    w,h=scene["width"],scene["height"]
    canvas=Image.new("RGBA",(w*scale,h*scale))
    by_id={layer["id"]:layer for layer in scene["layers"]}
    for layer in scene["layers"]:
        if not layer["visible"] or not layer["opacity"]:
            continue
        points=[(round(x*scale),round(y*scale)) for x,y in dl.outline(layer)]
        clips=layer.get("clips") or []
        mask=dl.clip_mask(canvas.size,clips,by_id,scale) if clips else None
        rgba=dl.rgb(layer["fill"])+(round(layer["opacity"]*255),)
        if layer.get("gradient") is not None:
            overlay=dl.styled_fill(canvas.size,points,layer,scale)
        else:
            overlay=Image.new("RGBA",canvas.size)
            ImageDraw.Draw(overlay).polygon(points,fill=rgba)
        dl.composite(canvas,overlay,mask)
        stroke=layer.get("stroke")
        if stroke is not None:
            overlay=Image.new("RGBA",canvas.size)
            width=max(1,round(stroke["width"]*scale))
            ink=dl.rgb(stroke["color"])+(rgba[3],)
            draw=ImageDraw.Draw(overlay)
            draw.line(points+[points[0]],fill=ink,width=width,joint="curve")
            radius=(width-1)/2
            for x,y in points:
                draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=ink)
            dl.composite(canvas,overlay,mask)
    output=io.BytesIO()
    canvas.resize((w,h),Image.Resampling.LANCZOS).save(output,format="PNG")
    return output.getvalue()


class RasterParityTests(unittest.TestCase):
    def assert_parity(self,scene):
        result=dl.preview({"scene":scene})
        self.assertEqual(base64.b64decode(result["image"]["png_base64"]),reference(scene))

    def test_effects(self):
        for family in temporal.OPERATORS:
            clip=temporal.example(family)
            for index in (0,3,6,9):
                with self.subTest(family=family,index=index):
                    scene,_=temporal.scene_at(clip,temporal.frame_time(clip,index))
                    self.assert_parity(scene)

    def test_clipped_gradient_and_stroke(self):
        rng=random.Random(729)
        for n in (32,96,256,512):
            for i in range(4):
                scene={"schema":dl.SCHEMA,"width":n,"height":n,"layers":[]}
                for j in range(8):
                    x,y=rng.uniform(-n,n),rng.uniform(-n,n)
                    w,h=rng.uniform(1,n),rng.uniform(1,n)
                    layer={"id":f"l{j}","kind":"ellipse" if j%2 else "rect",
                           "box":[x,y,w,h],"fill":"#a937cf",
                           "opacity":rng.choice([0,.001,.2,.5,1]),"visible":j!=0}
                    if j%3!=0:
                        layer["gradient"]={"center":[x,y],"radius":w,"stops":[
                            {"offset":0,"color":"#001122","alpha":rng.choice([0,1])},
                            {"offset":1,"color":"#abcdef","alpha":rng.choice([0,1])}]}
                    if j%4==0:
                        layer["stroke"]={"width":rng.uniform(.34,8),"color":"#1aabcd"}
                    if j>0:
                        layer["clips"]=[{"id":"l0","mode":"subtract" if i%2 else "intersect"}]
                    scene["layers"].append(layer)
                with self.subTest(size=n,case=i):
                    self.assert_parity(scene)

    def test_shared_clip_mask(self):
        clip=temporal.example("water")
        scene,_=temporal.scene_at(clip,0)
        with patch.object(dl,"clip_mask",wraps=dl.clip_mask) as masks:
            dl.preview({"scene":scene})
            self.assertEqual(masks.call_count,1)
        self.assert_parity(scene)
