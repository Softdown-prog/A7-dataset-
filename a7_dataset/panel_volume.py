"""Authenticated panel adapter for explicit native volumetric animation previews.

No model, corpus, queue or library writes. Output is isolated per request.
"""
import base64
from io import BytesIO
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from .batch import digest, json_bytes
from .volume_engine.volume_animation_preview import run
from .volume_engine.volumetric import MAX_FRAME_SIZE, DIRECTIONS

CONTRACT = "A7_PANEL_VOLUME_ANIMATION_PREVIEW_V1"


def capabilities():
    return {"contract": CONTRACT, "endpoint": "volume-animation-preview",
            "recipeContract": "A7_VOLUMETRIC_V1",
            "rigContract": "A7_VOLUME_RIG_V1",
            "clipContract": "A7_VOLUME_CLIP_V1",
            "maskContract": "A7_VOLUME_MASK_SPEC_V1",
            "sizeRange": [32, MAX_FRAME_SIZE], "defaultSize": 96,
            "directions": list(DIRECTIONS), "clipsPerRequest": 1,
            "persistent": False, "training": False}


def _payload(raw, media_type):
    return {"sha256": digest(raw), "bytes": len(raw), "media_type": media_type,
            "base64": base64.b64encode(raw).decode("ascii")}


def animation_preview(data):
    """Render one explicit clip and package the actual outputs plus replay inputs."""
    required = {"recipe", "clip"}
    optional = {"size", "mask_spec"}
    if not isinstance(data, dict) or not required <= data.keys() or data.keys() - required - optional:
        raise ValueError("expected recipe, clip, optional size and mask_spec")
    recipe, clip = data["recipe"], data["clip"]
    size = data.get("size", 96)
    spec = data.get("mask_spec")
    if not isinstance(recipe, dict) or not isinstance(clip, dict):
        raise ValueError("expected recipe and clip objects")
    if "mask_spec" in data and not isinstance(spec, dict):
        raise ValueError("expected mask_spec object")
    if type(size) is not int or not 32 <= size <= MAX_FRAME_SIZE:
        raise ValueError(f"Expected size 32..{MAX_FRAME_SIZE}")
    inputs = {"recipe.json": json_bytes(recipe), "clip.json": json_bytes(clip)}
    if spec is not None:
        inputs["mask_spec.json"] = json_bytes(spec)
    with tempfile.TemporaryDirectory(prefix="a7-panel-volume-") as directory:
        root = Path(directory)
        manifest, = run(recipe, [clip], root, size, mask_spec=spec)
        folder = root / manifest["id"]
        spritesheet = (folder / manifest["spritesheet"]).read_bytes()
        overview = (folder / manifest["overview"]).read_bytes()
        # Archive only files produced in this private temporary directory.
        # Native PNG/GIF data is already compressed; do not quantize or resize.
        archive = BytesIO()
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
            for name, raw in inputs.items():
                bundle.writestr("inputs/" + name, raw)
            bundle.writestr("inputs/request.json", json_bytes({"size": size}))
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    name = "preview/" + path.relative_to(folder).as_posix()
                    bundle.write(path, name, compress_type=ZIP_STORED
                                 if path.suffix in (".png", ".gif") else ZIP_DEFLATED)
        return {"contract": CONTRACT, "status": "review_required",
                "art_approved": False, "training_approved": False,
                "runtime_promotion": False,
                "input_sha256": {name: digest(raw) for name, raw in inputs.items()},
                "manifest": manifest,
                "spritesheet": _payload(spritesheet, "image/png"),
                "overview": _payload(overview, "image/gif"),
                "bundle": _payload(archive.getvalue(), "application/zip")}
