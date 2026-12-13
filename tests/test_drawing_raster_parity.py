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

    def test_solid_shapes_and_wide_strokes(self):
        rng=random.Random(918)
        for n in (32,96,256,512):
            for i in range(5):
                scene={"schema":dl.SCHEMA,"width":n,"height":n,"layers":[]}
                for j in range(8):
                    x,y=rng.uniform(-n/2,n),rng.uniform(-n/2,n)
                    w,h=rng.uniform(.1,n/2),rng.uniform(.1,n/2)
                    kind=("rect","ellipse","polygon","bezier")[j%4]
                    layer={"id":f"l{j}","kind":kind,"fill":"#a937cf",
                           "opacity":rng.choice([.001,.2,.5,1]),"visible":True}
                    def point():
                        return [x+rng.random()*w,y+rng.random()*h]
                    if kind in ("rect","ellipse"):
                        layer["box"]=[x,y,w,h]
                    elif kind=="polygon":
                        layer["points"]=[point() for _ in range(7)]
                    else:
                        layer["start"]=[x,y]
                        layer["segments"]=[point()+point()+point() for _ in range(3)]
                    layer["stroke"]={"width":rng.choice([1/3,2/3,1,3,16,64]),"color":"#012345"}
                    if j>0 and i%3:
                        layer["clips"]=[{"id":"l0","mode":"subtract" if i%2 else "intersect"}]
                    scene["layers"].append(layer)
                with self.subTest(size=n,case=i):
                    self.assert_parity(scene)

    def test_sparse_solid_scene(self):
        rng=random.Random(21)
        scene={"schema":dl.SCHEMA,"width":512,"height":512,"layers":[]}
        for i in range(96):
            x,y=rng.randrange(10,480),rng.randrange(10,480)
            scene["layers"].append({"id":f"s{i}","kind":"rect" if i%2 else "ellipse",
                "box":[x,y,12,18],"fill":"#4c8eaa","opacity":.7,"visible":True,
                "stroke":{"color":"#e6a788","width":2}})
        self.assert_parity(scene)
