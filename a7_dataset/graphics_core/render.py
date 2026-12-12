"""Layered RGBA preview, explicit backend, canonical identity and no persistence."""
import base64
import hashlib
from io import BytesIO
import json
from PIL import Image

from . import scene as contract, skia_backend


def capabilities():
    from .attachment import SCHEMA as attachment_schema
    try:
        skia = skia_backend.load()
        available, version = True, skia.__version__
    except ValueError:
        available, version = False, None
    return {"schema": contract.SCHEMA, "endpoint": "/api/v1/graphics-preview",
            "exampleEndpoint": "/api/v1/graphics-example",
            "attachmentEndpoint": "/api/v1/graphics-attachment-preview",
            "attachmentSchema": attachment_schema, "editableAttachment": True,
            "pathBackend": "skia-cpu", "pathBackendAvailable": available,
            "skiaVersion": version, "layerKinds": ["path", "foundation"],
            "paints": ["solid", "linear", "radial"],
            "sizeRange": [32, 1024], "maxLayers": contract.MAX_LAYERS,
            "maxCommands": contract.MAX_COMMANDS, "maxPixelLayers": contract.MAX_PIXEL_LAYERS,
            "persistent": False, "training": False}


def render(scene):
    contract.validate(scene)
    size = scene["size"]
    skia = (skia_backend.load() if any(l["kind"] == "path" for l in scene["layers"])
            else None)
    result = Image.new("RGBA", (size, size))
    for layer in scene["layers"]:
        if not layer["visible"] or layer["opacity"] == 0:
            continue
        if layer["kind"] == "path":
            image = skia_backend.rasterize(skia, layer, size)
        else:
            from .. import foundation_composition as legacy
            image = legacy.rasterize({"schema": legacy.SCHEMA, "size": size,
                                      "supersample": 1, "layers": [layer["geometry"]]})
        with image:
            if layer["opacity"] != 1:
                image.putalpha(image.getchannel("A").point(
                    [round(v * layer["opacity"]) for v in range(256)]))
            result.alpha_composite(image)
    return result


def preview(scene):
    with render(scene) as image:
        bbox = image.getchannel("A").getbbox()
        buf = BytesIO()
        image.save(buf, format="PNG", compress_level=6)
    raw = buf.getvalue()
    canonical = json.dumps(scene, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True, allow_nan=False).encode()
    uses_skia = any(l["kind"] == "path" for l in scene["layers"])
    return {"schema": "A7_GRAPHICS_PREVIEW_V1", "recipe": scene,
            "recipe_sha256": hashlib.sha256(canonical).hexdigest(),
            "backend": "skia-cpu+pillow" if uses_skia else "foundation-pillow",
            "skia_version": skia_backend.load().__version__ if uses_skia else None,
            "alpha_bbox": list(bbox) if bbox else None,
            "image": {"media_type": "image/png", "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(),
                      "png_base64": base64.b64encode(raw).decode("ascii")},
            "status": "review_required", "art_approved": False,
            "training_approved": False, "runtime_promotion": False}
