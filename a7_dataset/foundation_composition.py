"""Ordered, non-destructive composition of foundation shapes on transparent RGBA.

Paint each layer at the requested sampling resolution and reduce only the
finished composite. No corpus sampling, file access, or learned model.
"""
import base64
from io import BytesIO
import re

from PIL import Image

from . import foundation_geometry as foundation
from . import foundation_preview as raster
from . import foundation_transform as affine
from . import foundation_region as regions
from . import foundation_shape_boolean as shape_boolean
from .canvas_geometry import fields, number, vector

SCHEMA = "A7_FOUNDATION_COMPOSITION_V1"
RESULT = "A7_FOUNDATION_COMPOSITION_PREVIEW_V1"
LAYER_FIELDS = ("id", "family", "program", "style", "offset", "opacity", "visible")


def capabilities():
    return {"schema": SCHEMA, "resultSchema": RESULT,
            "endpoint": "/api/v1/foundation-composition-preview",
            "layerFields": list(LAYER_FIELDS), "optionalLayerFields": ["transform","region","shape_boolean"],
            "shape_boolean": shape_boolean.capabilities(),
            "region": regions.capabilities(),
            "transform": affine.capabilities(), "families": list(foundation.FAMILIES),
            "sizeRange": list(raster.SIZE_RANGE), "supersamples": list(raster.SUPERSAMPLES),
            "defaultSupersample": 4, "offsetRange": [-1,1],
            "offsetUnit": "normalized_canvas", "opacityRange": [0,1],
            "layerOrder": "back_to_front", "blend": "source_over",
            "background": "transparent", "persistent": False}


def validate(recipe):
    fields(recipe, ["schema","size","supersample","layers"])
    raster.require(recipe["schema"] == SCHEMA, "invalid composition schema")
    size, ss, layers = (recipe[k] for k in ("size","supersample","layers"))
    raster.require(type(size) is int and raster.SIZE_RANGE[0] <= size <= raster.SIZE_RANGE[1],
                   "invalid size")
    raster.require(type(ss) is int and ss in raster.SUPERSAMPLES, "invalid supersample")
    raster.require(isinstance(layers,list) and layers, "expected nonempty layer list")
    ids = set()
    for layer in layers:
        raster.require(isinstance(layer,dict) and set(LAYER_FIELDS) <= layer.keys()
                       and not layer.keys()-set(LAYER_FIELDS)-{"transform","region","shape_boolean"}, "invalid layer fields")
        if "transform" in layer:
            affine.validate_matrix(layer["transform"])
        ident = layer["id"]
        raster.require(isinstance(ident,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}",ident)
                       and ident not in ids, "invalid or duplicate layer id")
        ids.add(ident)
        offset = vector(layer["offset"],2)
        raster.require(all(-1 <= v <= 1 for v in offset), "invalid layer offset")
        opacity = number(layer["opacity"])
        raster.require(0 <= opacity <= 1 and type(layer["visible"]) is bool,
                       "invalid layer opacity or visibility")
        # Hidden layers must also remain valid editable geometry.
        raster.validate(layer["family"],layer["program"],size,layer["style"],ss)
        if "region" in layer:
            regions.resolve(layer)
        if "shape_boolean" in layer:
            shape_boolean.validate(layer,size,ss)
    return recipe


def rasterize(recipe):
    validate(recipe)
    size, ss = recipe["size"], recipe["supersample"]
    resolution = size*ss
    composite = Image.new("RGBA",(resolution,resolution))
    for layer in recipe["layers"]:
        if not layer["visible"] or layer["opacity"] == 0:
            continue
        if "shape_boolean" in layer:
            image = shape_boolean.rasterize(layer,size,ss)
        elif "region" in layer:
            image = regions.rasterize(layer,size,ss)
        else:
            image = raster._rasterize_supersampled(
                layer["family"],layer["program"],size,layer["style"],ss,
                offset=tuple(layer["offset"]), transform=layer.get("transform", affine.IDENTITY))
        opacity = layer["opacity"]
        if opacity != 1:
            # Apply opacity to the entire layer after fill/stroke composition.
            image.putalpha(image.getchannel("A").point([round(v*opacity) for v in range(256)]))
        composite.alpha_composite(image)
        image.close()
    return raster.downsample(composite,size,ss)


def preview(recipe):
    image = rasterize(recipe)
    buffer = BytesIO()
    image.save(buffer,format="PNG",compress_level=6)
    raw = buffer.getvalue()
    bbox = image.getchannel("A").getbbox()
    return {"schema": RESULT, "recipe": recipe,
            "recipe_sha256": foundation.digest(foundation.canonical(recipe)),
            "layers": [{"id":layer["id"],"visible":layer["visible"],
                        "program_sha256":foundation.digest(foundation.canonical(layer["program"]))}
                       for layer in recipe["layers"]],
            "alpha_bbox": list(bbox) if bbox is not None else None,
            "image": {"media_type":"image/png","bytes":len(raw),
                      "sha256":foundation.digest(raw),
                      "png_base64":base64.b64encode(raw).decode("ascii")},
            "status":"review_required","art_approved":False,"training_approved":False,
            "runtime_promotion":False}
