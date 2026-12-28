"""Isolated, stateless drawing workspace; no dataset or training side effects."""
import base64
import hashlib
import io
import json
import math
import re

import numpy as np
from PIL import Image, ImageDraw, ImageChops

SCHEMA = "A7_DRAWING_LAB_SCENE_V1"
MAX_LAYERS = 10_000
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
ID = re.compile(r"[a-zA-Z0-9_-]{1,48}")
STYLE_FIELDS = {"gradient", "stroke", "group", "clips"}


def number(v):
    if type(v) not in (int, float) or not math.isfinite(v) or not -1024 <= v <= 1024:
        raise ValueError("invalid coordinate")
    return v


def pair(v):
    if not isinstance(v, list) or len(v) != 2:
        raise ValueError("expected coordinate pair")
    return [number(x) for x in v]


def rgb(value):
    if not isinstance(value, str) or not COLOR.fullmatch(value):
        raise ValueError("color must be #RRGGBB")
    return tuple(int(value[i:i+2],16) for i in (1,3,5))


def validate_style(layer):
    gradient = layer.get("gradient")
    if gradient is not None:
        if not isinstance(gradient,dict):
            raise ValueError("invalid gradient")
        if set(gradient)=={"start","end","stops"}:
            a,b=pair(gradient["start"]),pair(gradient["end"])
            if math.hypot(b[0]-a[0],b[1]-a[1]) < 0.001:
                raise ValueError("gradient endpoints too close")
        elif set(gradient)=={"center","radius","stops"}:
            pair(gradient["center"])
            if not 0.001<=number(gradient["radius"])<=1024:
                raise ValueError("invalid radial gradient radius")
        else:
            raise ValueError("invalid gradient fields")
        stops=gradient["stops"]
        if not isinstance(stops,list) or not 2<=len(stops)<=16:
            raise ValueError("expected 2 to 16 gradient stops")
        offsets=[]
        for stop in stops:
            if not isinstance(stop,dict) or set(stop) not in ({"offset","color"},{"offset","color","alpha"}):
                raise ValueError("invalid gradient stop")
            offsets.append(number(stop["offset"]))
            rgb(stop["color"])
            if not 0<=number(stop.get("alpha",1))<=1:
                raise ValueError("invalid gradient stop alpha")
        if offsets[0]!=0 or offsets[-1]!=1 or any(a>=b for a,b in zip(offsets,offsets[1:])):
            raise ValueError("gradient stops must increase from 0 to 1")
    stroke=layer.get("stroke")
    if stroke is not None:
        if not isinstance(stroke,dict) or set(stroke)!={"color","width"}:
            raise ValueError("invalid stroke")
        rgb(stroke["color"])
        if not 1/3<=number(stroke["width"])<=64:
            raise ValueError("stroke width outside 1/3 to 64 pixels")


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
        if not isinstance(kind,str) or kind not in fields or set(layer)-STYLE_FIELDS != {"id", "kind", "fill", "opacity", "visible"} | fields[kind]:
            raise ValueError("invalid layer fields")
        ident = layer["id"]
        if not isinstance(ident, str) or not ID.fullmatch(ident) or ident in ids:
            raise ValueError("invalid or duplicate layer id")
        ids.add(ident)
        if not isinstance(layer["fill"], str) or not COLOR.fullmatch(layer["fill"]):
            raise ValueError("fill must be #RRGGBB")
        if type(layer["visible"]) is not bool or not 0 <= number(layer["opacity"]) <= 1:
            raise ValueError("invalid layer appearance")
        group=layer.get("group")
        if group is not None and (not isinstance(group,str) or not ID.fullmatch(group)):
            raise ValueError("invalid group id")
        clips=layer.get("clips")
        if clips is not None:
            if not isinstance(clips,list) or len(clips)>4:
                raise ValueError("expected up to four clip references")
            for clip in clips:
                if not isinstance(clip,dict) or set(clip)!={"id","mode"} or not isinstance(clip["id"],str) or not ID.fullmatch(clip["id"]) or clip["id"]==ident or clip["mode"] not in ("intersect","subtract"):
                    raise ValueError("invalid clip reference")
        validate_style(layer)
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
    for layer in layers:
        for clip in layer.get("clips") or []:
            if clip["id"] not in ids:
                raise ValueError("clip source not found")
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


def _gradient_tile(size, points, layer, scale):
    """Rasterize the gradient only within the original full-mask bounds."""
    gradient=layer["gradient"]
    mask=Image.new("L",size)
    ImageDraw.Draw(mask).polygon(points,fill=round(layer["opacity"]*255))
    bounds=mask.getbbox()
    if not bounds:
        return None,None
    x0,y0,x1,y1=bounds
    x=(np.arange(x0,x1,dtype=np.float64)+0.5)/scale
    y=(np.arange(y0,y1,dtype=np.float64)+0.5)/scale
    if "center" in gradient:
        cx,cy=gradient["center"]
        t=np.clip(np.hypot(x[None,:]-cx,y[:,None]-cy)/gradient["radius"],0,1)
    else:
        (ax,ay),(bx,by)=gradient["start"],gradient["end"]
        dx,dy=bx-ax,by-ay
        t=np.clip(((x[None,:]-ax)*dx+(y[:,None]-ay)*dy)/(dx*dx+dy*dy),0,1)
    stops=gradient["stops"]
    offsets=[s["offset"] for s in stops]
    colors=[rgb(s["color"]) for s in stops]
    pixels=np.empty((y1-y0,x1-x0,4),dtype=np.uint8)
    for channel in range(3):
        pixels[:,:,channel]=np.rint(np.interp(t,offsets,[c[channel] for c in colors])).astype(np.uint8)
    stop_alpha=np.interp(t,offsets,[s.get("alpha",1) for s in stops])
    pixels[:,:,3]=np.rint(np.asarray(mask.crop(bounds))*stop_alpha).astype(np.uint8)
    return Image.fromarray(pixels),bounds


def styled_fill(size, points, layer, scale):
    """Full-canvas gradient image for existing callers."""
    tile,bounds=_gradient_tile(size,points,layer,scale)
    overlay=Image.new("RGBA",size)
    if tile is not None:
        overlay.paste(tile,bounds[:2])
    return overlay


def clip_mask(size, clips, by_id, scale):
    """Geometry-only masks; references do not evaluate other layer styles."""
    mask=Image.new("L",size,255)
    for clip in clips:
        shape=Image.new("L",size)
        pts=[(round(x*scale),round(y*scale)) for x,y in outline(by_id[clip["id"]])]
        ImageDraw.Draw(shape).polygon(pts,fill=255)
        if clip["mode"]=="subtract":
            shape=ImageChops.invert(shape)
        mask=ImageChops.multiply(mask,shape)
    return mask


def composite(canvas, overlay, mask):
    if mask is not None:
        overlay.putalpha(ImageChops.multiply(overlay.getchannel("A"),mask))
    canvas.alpha_composite(overlay)


def _solid_tile(canvas, points, ink, mask, width=None):
    """Draw a bounded solid fill or stroke with the original Pillow primitives."""
    if not ink[3]:
        return
    # A full stroke width plus two pixels is conservative for round joins.
    pad=0 if width is None else width+2
    x0=max(0,min(x for x,y in points)-pad)
    y0=max(0,min(y for x,y in points)-pad)
    x1=min(canvas.width,max(x for x,y in points)+pad+1)
    y1=min(canvas.height,max(y for x,y in points)+pad+1)
    if x1<=x0 or y1<=y0:
        return
    tile=Image.new("RGBA",(x1-x0,y1-y0))
    local=[(x-x0,y-y0) for x,y in points]
    draw=ImageDraw.Draw(tile)
    if width is None:
        draw.polygon(local,fill=ink)
    else:
        draw.line(local+[local[0]],fill=ink,width=width,joint="curve")
        radius=(width-1)/2
        for x,y in local:
            draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=ink)
    if mask is not None:
        tile.putalpha(ImageChops.multiply(tile.getchannel("A"),mask.crop((x0,y0,x1,y1))))
    canvas.alpha_composite(tile,dest=(x0,y0))


def append_path(lines, pts):
    lines.append("    ctx.moveTo(%s, %s);" % tuple(pts[0]))
    lines.extend("    ctx.lineTo(%s, %s);" % tuple(pt) for pt in pts[1:])
    lines.append("    ctx.closePath();")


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
    by_id={l["id"]:l for l in scene["layers"]}
    previous_clips=None
    previous_mask=None
    for layer in scene["layers"]:
        if not layer["visible"] or not layer["opacity"]:
            continue
        pts=outline(layer)
        clips=layer.get("clips") or []
        # Keep at most one shared clip mask per preview; geometry is immutable.
        if clips!=previous_clips:
            previous_mask=clip_mask(canvas.size,clips,by_id,scale) if clips else None
            previous_clips=clips
        mask=previous_mask
        # Transparent layer, then source-over composition.
        rgba=tuple(int(layer["fill"][i:i+2],16) for i in (1,3,5))+(round(layer["opacity"]*255),)
        points=[(round(x*scale),round(y*scale)) for x,y in pts]
        gradient=layer.get("gradient")
        stroke=layer.get("stroke")
        if gradient is not None:
            tile,bounds=_gradient_tile(canvas.size,points,layer,scale)
            if tile is not None:
                if mask is not None:
                    tile.putalpha(ImageChops.multiply(tile.getchannel("A"),mask.crop(bounds)))
                canvas.alpha_composite(tile,dest=bounds[:2])
        else:
            _solid_tile(canvas,points,rgba,mask)
        if stroke is not None:
            width=max(1,round(stroke["width"]*scale))
            ink=rgb(stroke["color"])+(rgba[3],)
            _solid_tile(canvas,points,ink,mask,width)
        if clips:
            lines.extend(["    ctx.save();","    try {"])
            for clip in clips:
                lines.append("    ctx.beginPath();")
                if clip["mode"]=="subtract":
                    # All allowed shape coordinates and strokes fit this outer path.
                    lines.append("    ctx.rect(-4096, -4096, 8192, 8192);")
                append_path(lines,outline(by_id[clip["id"]]))
                lines.append('    ctx.clip("evenodd");')
        lines.append("    ctx.beginPath();")
        append_path(lines,pts)
        lines.append("    ctx.globalAlpha = %s;" % layer["opacity"])
        if gradient is not None:
            if "center" in gradient:
                args=[*gradient["center"],0,*gradient["center"],gradient["radius"]]
                method="createRadialGradient"
            else:
                args=gradient["start"]+gradient["end"]
                method="createLinearGradient"
            lines.append("    { const gradient = ctx.%s(%s);" % (method,", ".join(map(str,args))))
            for stop in gradient["stops"]:
                color=stop["color"]
                if "alpha" in stop:
                    color="rgba(%s, %s, %s, %s)" % (*rgb(color),stop["alpha"])
                lines.append("      gradient.addColorStop(%s, %s);" % (stop["offset"],json.dumps(color)))
            lines.extend(["      ctx.fillStyle = gradient;", "      ctx.fill(); }"])
        else:
            lines.extend(["    ctx.fillStyle = %s;" % json.dumps(layer["fill"]), "    ctx.fill();"])
        if stroke is not None:
            lines.extend(["    ctx.setLineDash([]);", '    ctx.lineJoin = "round";',
                          "    ctx.lineWidth = %s;" % stroke["width"],
                          "    ctx.strokeStyle = %s;" % json.dumps(stroke["color"]), "    ctx.stroke();"])
        if clips:
            lines.append("    } finally { ctx.restore(); }")
    lines.extend(["  } finally { ctx.restore(); }","}",""])
    output=io.BytesIO()
    canvas.resize((w,h),Image.Resampling.LANCZOS).save(output,format="PNG")
    png=output.getvalue()
    return {"schema":"A7_DRAWING_LAB_PREVIEW_V1","scene":scene,
            "scene_sha256":hashlib.sha256(json.dumps(scene,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest(),
            "image":{"png_base64":base64.b64encode(png).decode(),"sha256":hashlib.sha256(png).hexdigest()},
            "typescript":"\n".join(lines),"status":"review_required","training_approved":False,"art_approved":False}
