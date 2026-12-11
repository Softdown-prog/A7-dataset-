"""Rasterize original foundation programs with explicit paint, independent of training.

Geometry stays declarative; curves are tessellated only at raster time.
"""
import base64
import math
from io import BytesIO

from PIL import Image, ImageDraw

from . import foundation_geometry as foundation
from .canvas_geometry import fields, number, apply
from .foundation_transform import IDENTITY

SCHEMA = "A7_FOUNDATION_PREVIEW_V1"
SIZE_RANGE = (32, 1024)
SUPERSAMPLES = (1, 2, 4)
OPEN = {"point", "segment", "polyline", "quadratic", "cubic"}
# Maximum analytic chord deviation in supersampled pixels.
CURVE_ERROR = .125


def capabilities():
    return {"schema": SCHEMA, "endpoint": "/api/v1/foundation-preview",
            "program": foundation.PROGRAM, "families": list(foundation.FAMILIES),
            "sizeRange": list(SIZE_RANGE), "supersamples": list(SUPERSAMPLES),
            "defaultSupersample": 4, "colorFormat": "RGBA8",
            "strokeUnit": "output_pixels", "pointPaint": "round_stroke_marker",
            "background": "transparent", "raster": True}


def require(ok, message):
    foundation.require(ok, message)


def color(value):
    if value is None:
        return None
    require(isinstance(value, list) and len(value) == 4
            and all(type(v) is int and 0 <= v <= 255 for v in value)
            and value[3] > 0, "expected visible RGBA8 or null")
    return tuple(value)


def validate(family, program, size, style, supersample):
    require(isinstance(family, str) and family in foundation.FAMILIES,
            "unsupported foundation family")
    fields(program, ["schema", "coordinates", "commands"])
    cmds = program["commands"]
    require(isinstance(cmds, list) and 1 <= len(cmds) <= 11, "invalid foundation path")
    for c in cmds:
        fields(c, ["op", "args"])
        require(isinstance(c["op"], str) and isinstance(c["args"], list),
                "invalid command")
    foundation.validate_program(family, program)
    require(type(size) is int and SIZE_RANGE[0] <= size <= SIZE_RANGE[1], "invalid size")
    require(type(supersample) is int and supersample in SUPERSAMPLES, "invalid supersample")
    fields(style, ["fill", "stroke", "stroke_width"])
    fill, stroke = color(style["fill"]), color(style["stroke"])
    width = number(style["stroke_width"])
    require(0 <= width <= size, "invalid stroke width")
    require((stroke is None and width == 0) or (stroke is not None and width >= .25),
            "stroke and width must agree")
    require(fill is not None or stroke is not None, "paint required")
    if family in OPEN:
        require(fill is None and stroke is not None, "open paths require stroke and no fill")
    return fill, stroke, width


def _bezier(points, t):
    # de Casteljau evaluation in supersampled pixel space.
    level = points
    while len(level) > 1:
        level = [tuple(a + t*(b-a) for a, b in zip(p, q))
                 for p, q in zip(level, level[1:])]
    return level[0]


def _curve_points(points):
    degree = len(points)-1
    bound = degree*(degree-1)*max(
        math.hypot(*(r[k]-2*q[k]+p[k] for k in (0,1)))
        for p,q,r in zip(points, points[1:], points[2:]))
    n = max(1, math.ceil(math.sqrt(bound/(8*CURVE_ERROR))))
    return [_bezier(points, i/n) for i in range(n+1)]


def _path(family, commands, resolution, transform=IDENTITY):
    """Tessellate after affine geometry mapping, in pixel-centre coordinates."""
    identity = tuple(transform) == IDENTITY

    def xy(x,y):
        if not identity:
            x,y = apply(transform, (x,y))
        return (x*resolution-.5, y*resolution-.5)

    if family in ("circle", "ellipse"):
        a = commands[0]["args"]
        cx,cy,rx = a[:3]
        ry,angle = (rx,0) if family=="circle" else a[3:5]
        # The Frobenius norm bounds the linear map's amplification of the
        # second derivative. Preserve original sampling for identity.
        amplification = 1 if identity else math.hypot(*transform[:4])
        n = max(16, math.ceil(math.tau*math.sqrt(
            amplification*max(rx,ry)*resolution/(8*CURVE_ERROR))))
        ca,sa = math.cos(angle),math.sin(angle)
        pts = []
        for i in range(n):
            t = math.tau*i/n
            x,y = rx*math.cos(t),ry*math.sin(t)
            pts.append(xy(cx+x*ca-y*sa, cy+x*sa+y*ca))
        return pts
    if family == "rectangle":
        x,y,w,h = commands[0]["args"]
        return [xy(x,y),xy(x+w,y),xy(x+w,y+h),xy(x,y+h)]
    if family in ("quadratic","cubic"):
        a = commands[1]["args"]
        points = [xy(*commands[0]["args"])] + [xy(x,y) for x,y in zip(a[::2],a[1::2])]
        return _curve_points(points)
    return [xy(*c["args"]) for c in commands if c["op"] in ("moveTo","lineTo")]


def _paint(image, mask, rgba):
    # Composite once per paint operation so stroke joins don't multiply alpha.
    if rgba[3] != 255:
        mask = mask.point([round(i*rgba[3]/255) for i in range(256)])
    layer = Image.new("RGBA", image.size, (*rgba[:3],0))
    layer.putalpha(mask)
    image.alpha_composite(layer)


def _rasterize_supersampled(family, program, size, style, supersample, offset=(0,0), transform=IDENTITY):
    """Paint one validated shape at the sampling resolution, without reducing it."""
    fill, stroke, width = validate(family, program, size, style, supersample)
    resolution = size*supersample
    points = _path(family, program["commands"], resolution, transform)
    if offset != (0,0):
        dx,dy = (v*resolution for v in offset)
        points = [(x+dx,y+dy) for x,y in points]
    closed = family not in OPEN
    image = Image.new("RGBA", (resolution,resolution))
    if fill is not None:
        mask = Image.new("L", image.size)
        ImageDraw.Draw(mask).polygon(points, fill=255)
        _paint(image, mask, fill)
    if stroke is not None:
        mask = Image.new("L", image.size)
        draw = ImageDraw.Draw(mask)
        pixels = max(1, round(width*supersample))
        radius = (pixels-1)/2
        if len(points)>1:
            draw.line(points+points[:1] if closed else points, fill=255,
                      width=pixels, joint="curve")
        for x,y in points:
            draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=255)
        _paint(image, mask, stroke)
    return image


def downsample(image, size, supersample):
    if supersample != 1:
        # BOX averages subpixel coverage without Lanczos ringing.
        return image.resize((size,size), Image.Resampling.BOX)
    return image


def rasterize(family, program, size, style, supersample=4):
    image = _rasterize_supersampled(family, program, size, style, supersample)
    return downsample(image, size, supersample)


def preview(data):
    require(isinstance(data,dict) and {"family","program","size","style"} <= data.keys()
            and not data.keys()-{"family","program","size","style","supersample"},
            "expected family, program, size, style and optional supersample")
    family, program, size, style = (data[k] for k in ("family","program","size","style"))
    supersample = data.get("supersample",4)
    image = rasterize(family,program,size,style,supersample)
    buffer = BytesIO()
    image.save(buffer,format="PNG",compress_level=6)
    raw = buffer.getvalue()
    return {"schema":SCHEMA,"family":family,"program":program,
            "program_sha256":foundation.digest(foundation.canonical(program)),
            "size":size,"style":style,"supersample":supersample,
            "image":{"media_type":"image/png","bytes":len(raw),
                     "sha256":foundation.digest(raw),
                     "png_base64":base64.b64encode(raw).decode("ascii")},
            "status":"review_required","art_approved":False,"training_approved":False}
