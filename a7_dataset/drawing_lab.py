"""Isolated, stateless drawing workspace; no dataset or training side effects."""
import base64
import hashlib
import io
import json
import math
import re

from PIL import Image, ImageDraw

SCHEMA = "A7_DRAWING_LAB_SCENE_V1"
MAX_LAYERS = 128
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
ID = re.compile(r"[a-zA-Z0-9_-]{1,48}")


def number(v):
    if type(v) not in (int, float) or not math.isfinite(v) or not -1024 <= v <= 1024:
        raise ValueError("invalid coordinate")
    return v


def pair(v):
    if not isinstance(v, list) or len(v) != 2:
        raise ValueError("expected coordinate pair")
    return [number(x) for x in v]


def validate(scene):
    if not isinstance(scene, dict) or set(scene) != {"schema", "width", "height", "layers"} or scene["schema"] != SCHEMA:
        raise ValueError("invalid drawing scene")
    for key in ("width", "height"):
        if type(scene[key]) is not int or not 16 <= scene[key] <= 512:
            raise ValueError("preview dimensions must be integers from 16 to 512")
    layers = scene["layers"]
    if not isinstance(layers, list) or len(layers) > MAX_LAYERS:
        raise ValueError("invalid layers")
    ids = set()
    for layer in layers:
        if not isinstance(layer, dict):
            raise ValueError("invalid layer")
        kind = layer.get("kind")
        fields = {"rect": {"box"}, "ellipse": {"box"}, "polygon": {"points"}, "bezier": {"start", "segments"}}
        if kind not in fields or set(layer) != {"id", "kind", "fill", "opacity", "visible"} | fields[kind]:
            raise ValueError("invalid layer fields")
        ident = layer["id"]
        if not isinstance(ident, str) or not ID.fullmatch(ident) or ident in ids:
            raise ValueError("invalid or duplicate layer id")
        ids.add(ident)
        if not isinstance(layer["fill"], str) or not COLOR.fullmatch(layer["fill"]):
            raise ValueError("fill must be #RRGGBB")
        if type(layer["visible"]) is not bool or not 0 <= number(layer["opacity"]) <= 1:
            raise ValueError("invalid layer appearance")
        if kind in ("rect", "ellipse"):
            box = layer["box"]
            if not isinstance(box, list) or len(box) != 4:
                raise ValueError("expected x, y, width, height")
            x, y, w, h = map(number, box)
            if w <= 0 or h <= 0:
                raise ValueError("invalid dimensions")
        elif kind == "polygon":
            pts = layer["points"]
            if not isinstance(pts, list) or not 3 <= len(pts) <= 64:
                raise ValueError("invalid polygon")
            for pt in pts:
                pair(pt)
        else:
            pair(layer["start"])
            segments = layer["segments"]
            if not isinstance(segments, list) or not 1 <= len(segments) <= 16:
                raise ValueError("invalid bezier segments")
            for segment in segments:
                if not isinstance(segment, list) or len(segment) != 6:
                    raise ValueError("expected cubic control and end coordinates")
                for value in segment:
                    number(value)
    return scene


def outline(layer):
    """Canonical polygon approximation shared by PNG and generated TypeScript."""
    kind = layer["kind"]
    if kind == "polygon":
        return layer["points"]
    if kind in ("rect", "ellipse"):
        x, y, w, h = layer["box"]
        if kind == "rect":
            return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
        return [[x+w/2+w/2*math.cos(i*math.tau/96), y+h/2+h/2*math.sin(i*math.tau/96)] for i in range(96)]
    x, y = layer["start"]
    pts = [[x,y]]
    for a,b,c,d,e,f in layer["segments"]:
        for i in range(1,33):
            t=i/32
            u=1-t
            pts.append([u**3*x+3*u*u*t*a+3*u*t*t*c+t**3*e,
                        u**3*y+3*u*u*t*b+3*u*t*t*d+t**3*f])
        x,y=e,f
    return pts


def preview(data):
    if not isinstance(data, dict) or set(data) != {"scene"}:
        raise ValueError("expected scene object")
    scene = validate(data["scene"])
    w,h=scene["width"],scene["height"]
    scale=3
    canvas=Image.new("RGBA",(w*scale,h*scale))
    lines=["// A7 Drawing Lab: generated procedural Canvas 2D asset.",
           "export function drawAsset(ctx: CanvasRenderingContext2D): void {",
           "  ctx.save();", "  try {", '    ctx.globalCompositeOperation = "source-over";']
    for layer in scene["layers"]:
        if not layer["visible"] or not layer["opacity"]:
            continue
        pts=outline(layer)
        # Transparent layer, then source-over composition.
        rgba=tuple(int(layer["fill"][i:i+2],16) for i in (1,3,5))+(round(layer["opacity"]*255),)
        overlay=Image.new("RGBA",canvas.size)
        ImageDraw.Draw(overlay).polygon([(round(x*scale),round(y*scale)) for x,y in pts],fill=rgba)
        canvas.alpha_composite(overlay)
        lines.extend(["    ctx.beginPath();",
                      "    ctx.moveTo(%s, %s);" % tuple(pts[0])])
        lines.extend("    ctx.lineTo(%s, %s);" % tuple(pt) for pt in pts[1:])
        lines.extend(["    ctx.closePath();", "    ctx.globalAlpha = %s;" % layer["opacity"],
                      "    ctx.fillStyle = %s;" % json.dumps(layer["fill"]), "    ctx.fill();"])
    lines.extend(["  } finally { ctx.restore(); }","}",""])
    output=io.BytesIO()
    canvas.resize((w,h),Image.Resampling.LANCZOS).save(output,format="PNG")
    png=output.getvalue()
    return {"schema":"A7_DRAWING_LAB_PREVIEW_V1","scene":scene,
            "scene_sha256":hashlib.sha256(json.dumps(scene,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest(),
            "image":{"png_base64":base64.b64encode(png).decode(),"sha256":hashlib.sha256(png).hexdigest()},
            "typescript":"\n".join(lines),"status":"review_required","training_approved":False,"art_approved":False}
