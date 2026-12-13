"""Opt-in CPU relighting of authored vector surface maps, not a PBR renderer."""
import base64
from io import BytesIO
import math

import numpy as np
from PIL import Image

from ..batch import digest, json_bytes
from ..maps import encode
from . import scene as contract, surface_passes

SCHEMA = "A7_GRAPHICS_LIGHTING_V1"
RESULT = "A7_GRAPHICS_LIGHTING_PREVIEW_V1"
MAX_LIGHTS = 8
CHUNK = 65536


def capabilities():
    return {"schema": SCHEMA, "resultSchema": RESULT,
            "endpoint": "/api/v1/graphics-lighting-preview",
            "exampleEndpoint": "/api/v1/graphics-lighting-example",
            "inspectionEndpoint": "/api/v1/graphics-lighting-inspect",
            "inspectionSchema": "A7_GRAPHICS_LIGHTING_INSPECTION_V1",
            "available": surface_passes.capabilities()["available"],
            "lightKinds": ["directional", "point"], "maxLights": MAX_LIGHTS,
            "sizeRange": [32,1024], "model": "lambert_blinn_phong_diagnostic",
            "shadows": False, "persistent": False, "training": False}


def _vector(value, count, lo, hi):
    contract.require(isinstance(value,list) and len(value)==count,"invalid vector")
    return [contract.number(v,lo,hi) for v in value]


def _rgb(value):
    contract.require(isinstance(value,list) and len(value)==3 and
                     all(type(v) is int and 0<=v<=255 for v in value),"invalid light RGB")


def _material(value):
    contract.fields(value,("roughness","metallic","specular"))
    contract.number(value["roughness"],.04,1)
    contract.number(value["metallic"],0,1)
    contract.number(value["specular"],0,1)


def validate(request):
    contract.fields(request,("schema","surface","lighting"))
    contract.require(request["schema"]==SCHEMA,"invalid lighting schema")
    surface = surface_passes.validate(request["surface"])
    settings = request["lighting"]
    contract.fields(settings,("ambient","lights","default_material","materials","exposure"))
    contract.fields(settings["ambient"],("rgb","intensity"))
    _rgb(settings["ambient"]["rgb"])
    contract.number(settings["ambient"]["intensity"],0,2)
    contract.number(settings["exposure"],-4,4)
    _material(settings["default_material"])
    materials = settings["materials"]
    names = {s["material"] for s in surface["surfaces"].values()}
    contract.require(isinstance(materials,dict) and materials.keys()<=names,
                     "unknown material override")
    for spec in materials.values():
        _material(spec)
    lights = settings["lights"]
    contract.require(isinstance(lights,list) and len(lights)<=MAX_LIGHTS,
                     "invalid light count")
    for light in lights:
        contract.require(isinstance(light,dict),"invalid light")
        kind = light.get("kind")
        common = ("kind","rgb","intensity")
        if kind=="directional":
            contract.fields(light,common+("direction",))
            direction = _vector(light["direction"],3,-1,1)
            contract.require(math.hypot(*direction)>1e-8,"degenerate light direction")
        elif kind=="point":
            contract.fields(light,common+("position","range"))
            _vector(light["position"],3,-20,20)
            contract.number(light["range"],.01,40)
        else:
            raise ValueError("unknown light kind")
        _rgb(light["rgb"])
        contract.number(light["intensity"],0,8)
    return request


def _linear(rgb):
    x = np.asarray(rgb,dtype=np.float64)/255
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)


def _srgb(rgb):
    x = np.clip(rgb,0,1)
    return np.rint(np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)*255).astype(np.uint8)


def _unit(v):
    length = np.linalg.norm(v,axis=-1,keepdims=True)
    return np.divide(v,length,out=np.zeros_like(v),where=length>1e-12)


def _read(raw):
    with Image.open(BytesIO(raw)) as im:
        return np.array(im)


def _read_pass(raw, fmt):
    expected = {"RGBA8": (8,6), "L8": (8,0), "L16": (16,0)}[fmt]
    if (len(raw)<33 or raw[:8]!=b"\x89PNG\r\n\x1a\n"
            or raw[8:16]!=b"\x00\x00\x00\rIHDR" or tuple(raw[24:26])!=expected):
        raise ValueError("unexpected native PNG format: "+fmt)
    return _read(raw)


def shade(manifest, maps, settings):
    """Consume native aligned maps from surface_passes.build (trusted internal producer).

    Height is local authored Z in normalized canvas units, not camera distance.
    Material IDs choose properties; sRGB color channels are decoded to linear RGB.
    """
    size = manifest["size"][0]
    albedo, normal, emission, coverage, height, ids = (
        _read_pass(maps[key],fmt) for key,fmt in (("albedo","RGBA8"),("normal","RGBA8"),
            ("emissive","RGBA8"),("coverage","L8"),("height","L16"),("material_ids","L8")))
    for a in (albedo,normal,emission):
        if a.shape!=(size,size,4) or a.dtype!=np.uint8 or not np.array_equal(a[...,3],coverage):
            raise ValueError("unaligned RGBA pass")
    if (coverage.shape!=(size,size) or height.shape!=coverage.shape or ids.shape!=coverage.shape
            or not np.array_equal(ids>0,coverage>0)):
        raise ValueError("unaligned surface ownership")
    lo,hi = manifest["height"]["range"]
    if not (math.isfinite(lo) and math.isfinite(hi) and lo<hi and math.isfinite(hi-lo)):
        raise ValueError("invalid height range")
    lut = np.zeros((256,3),dtype=np.float64)
    known = np.zeros(256,dtype=bool)
    for material in manifest["materials"]:
        p = settings["materials"].get(material["name"],settings["default_material"])
        code = material["code"]
        if type(code) is not int or not 1<=code<=255 or known[code]:
            raise ValueError("invalid or duplicate material code")
        lut[code] = [p["roughness"],p["metallic"],p["specular"]]
        known[code] = True
    result = np.zeros_like(albedo)
    result[...,3] = coverage
    ys,xs = np.nonzero(coverage)
    ambient = _linear(settings["ambient"]["rgb"])*settings["ambient"]["intensity"]
    exposure = 2**settings["exposure"]
    lights = []
    for light in settings["lights"]:
        color = _linear(light["rgb"])*light["intensity"]
        if light["kind"]=="directional":
            lights.append((light,_unit(np.asarray(light["direction"],dtype=float)),color))
        else:
            lights.append((light,np.asarray(light["position"],dtype=float),color))
    for start in range(0,len(xs),CHUNK):
        yy,xx = ys[start:start+CHUNK],xs[start:start+CHUNK]
        codes = ids[yy,xx]
        if not known[codes].all():
            raise ValueError("unknown visible material ID")
        rough,metal,specular = lut[codes].T
        base = _linear(albedo[yy,xx,:3])
        n = _unit(normal[yy,xx,:3].astype(np.float64)/127.5-1)
        z = lo+(hi-lo)*height[yy,xx].astype(np.float64)/65535
        pos = np.stack(((xx+.5)/size,(yy+.5)/size,z),axis=-1)
        # Artistic ambient fill; no environment-map reflection.
        diffuse_color = base*(1-metal[:,None])
        f0 = (.04*(1-metal[:,None])+base*metal[:,None])*specular[:,None]
        power = 2+254*(1-rough)**2
        radiance = base*ambient
        for light,vector,color in lights:
            if light["kind"]=="point":
                delta = vector-pos
                dist = np.linalg.norm(delta,axis=-1)
                l = _unit(delta)
                falloff = np.maximum(0,1-dist/light["range"])**2
            else:
                l = np.broadcast_to(vector,n.shape)
                falloff = np.ones(len(xx))
            ndotl = np.clip(np.sum(n*l,axis=-1),0,1)
            half = _unit(l+np.array([0.,0.,1.]))
            ndoth = np.clip(np.sum(n*half,axis=-1),0,1)
            gloss = ndoth**power
            radiance += (diffuse_color+f0*gloss[:,None])*ndotl[:,None]*falloff[:,None]*color
        radiance += _linear(emission[yy,xx,:3])
        result[yy,xx,:3] = _srgb(radiance*exposure)
    return result


def build(request):
    validate(request)
    manifest,maps = surface_passes.build(request["surface"])
    raw = encode(shade(manifest,maps,request["lighting"]))
    report = {"schema": RESULT, "status": "review_required",
              "recipe_sha256": digest(json_bytes(request)),
              "lighting_sha256": digest(json_bytes(request["lighting"])),
              "surface_manifest": manifest, "size": manifest["size"],
              "model": "lambert_blinn_phong_diagnostic",
              "space": "linear_rgb", "tone_mapping": "exposure_then_clip",
              "point_falloff": "max(0,1-distance/range)^2",
              "surface_position": "normalized_canvas_xy_and_authored_height",
              "art_approved": False,"training_approved": False,"runtime_promotion": False,
              "image":{"path":"lit.png","sha256":digest(raw),"bytes":len(raw),"format":"RGBA8"}}
    return report,raw,maps


def preview(request):
    report,raw,maps = build(request)
    return {"manifest":report,"recipe":request,
            "image":dict(report["image"],png_base64=base64.b64encode(raw).decode("ascii")),
            "source_images":{key:{"png_base64":base64.b64encode(maps[key]).decode("ascii")}
                             for key in ("beauty","albedo","normal","emissive")}}


def example():
    surface = surface_passes.relief_example()
    surface["schema"] = surface_passes.TEXTURE_SCHEMA
    from .surface_texture import preset
    for name,kind in (("cloth","weave"),("belt","leather"),("clasp","brushed_metal")):
        surface["surfaces"][name]["texture"] = preset(kind)
    return {"schema":SCHEMA,"surface":surface,
            "lighting":{"ambient":{"rgb":[205,220,255],"intensity":.22},
                        "lights":[{"kind":"directional","rgb":[255,237,213],"intensity":.85,
                                   "direction":[-.6,-.5,1]},
                                  {"kind":"point","rgb":[124,192,255],"intensity":.8,
                                   "position":[.8,.35,1.15],"range":1.2}],
                        "default_material":{"roughness":.65,"metallic":0,"specular":.5},
                        "materials":{"fabric":{"roughness":.85,"metallic":0,"specular":.3},
                                     "leather":{"roughness":.55,"metallic":0,"specular":.5},
                                     "metal":{"roughness":.2,"metallic":.85,"specular":1}},
                        "exposure":0}}


def inspect(request):
    """One render, all original native PNGs plus lit, with receipts."""
    report,raw,maps = build(request)
    from .surface_integrity import validate as validate_maps
    manifest = report["surface_manifest"]
    validate_maps(manifest,maps,lit=raw,lit_receipt=report["image"])
    images = {key:{**manifest["channels"][key],
                   "png_base64":base64.b64encode(value).decode("ascii")}
              for key,value in maps.items()}
    images["lit"] = {**report["image"],"available":True,"color_space":"srgb",
                     "png_base64":base64.b64encode(raw).decode("ascii")}
    return {"schema":"A7_GRAPHICS_LIGHTING_INSPECTION_V1",
            "manifest":report,"recipe":request,"images":images}
