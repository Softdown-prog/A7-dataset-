"""Deterministic, streamed batches with explicit provenance."""
import hashlib
import json
import math
import platform
import random
import shutil
import tempfile
from pathlib import Path
import numpy as np
import PIL
from . import __version__
from .geometry import SPLITS
from .render import render
from .maps import supervision_maps

def digest(data):
    return hashlib.sha256(data).hexdigest()

def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def recipe_for(seed, index, size):
    family = tuple(SPLITS)[index % len(SPLITS)]
    local = int(digest(f"{seed}:{index}:{family}".encode())[:16], 16)
    rng = random.Random(local)
    az = rng.uniform(-math.pi, math.pi)
    elevation = rng.uniform(.55, 1.15)
    recipe = {
        "formula": family, "size": size,
        "rx": rng.uniform(.26, .60), "ry": rng.uniform(.30, .60),
        "depth": rng.uniform(.12, .46), "angle": rng.uniform(-math.pi, math.pi),
        "color": [rng.randint(50, 220) for _ in range(3)],
        "light": [math.cos(az)*math.cos(elevation), math.sin(az)*math.cos(elevation), math.sin(elevation)],
        "ambient": rng.uniform(.20, .40), "specular": rng.uniform(.02, .24),
    }
    return local, recipe

def generate(output, count, seed, size, recipes_only=False, maps=False):
    if maps and recipes_only:
        raise ValueError('maps require images')
    if not 5 <= count <= 100000 or not 32 <= size <= 256:
        raise ValueError("count 5..100000; size 32..256")
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".a7-", dir=output.parent))
    seen_recipes, seen_images = set(), set()
    counts = {"train": 0, "validation": 0, "test": 0}
    try:
        if not recipes_only:
            (stage / "images").mkdir()
        if maps:
            (stage / "maps").mkdir()
        manifest = stage / "manifest.jsonl"
        manifest_hash = hashlib.sha256()
        with manifest.open("wb") as stream:
            for i in range(count):
                local, recipe = recipe_for(seed, i, size)
                key = digest(json_bytes(recipe))
                if key in seen_recipes:
                    raise ValueError("duplicate recipe")
                seen_recipes.add(key)
                family = recipe["formula"]
                split = SPLITS[family]
                name, sha = None, None
                if not recipes_only:
                    png, rgba = render(recipe)
                    pixel_hash = digest(rgba.tobytes())
                    if pixel_hash in seen_images:
                        raise ValueError("duplicate raster")
                    seen_images.add(pixel_hash)
                    name = f"images/{key}.png"
                    (stage / name).write_bytes(png)
                    sha = digest(png)
                row = {
                    "schema": "A7_DATASET_SAMPLE_V1", "id": key, "family": family,
                    "split": split, "seed": local, "recipe": recipe,
                    "description": f"{family} relief, radii {recipe['rx']:.3f}/{recipe['ry']:.3f}, depth {recipe['depth']:.3f}, RGB {recipe['color']}, directional lighting",
                    "provenance": {"source": "original_analytic_formula", "generator": __version__},
                    "image": name, "image_sha256": sha,
                }
                if maps:
                    row["maps"] = {}
                    for kind, data in supervision_maps(recipe).items():
                        rel = f"maps/{key}-{kind}.png"
                        (stage / rel).write_bytes(data)
                        row["maps"][kind] = {"path": rel, "sha256": digest(data)}
                line = json_bytes(row) + b"\n"
                stream.write(line)
                manifest_hash.update(line)
                counts[split] += 1
        summary = {"schema": "A7_DATASET_BATCH_V1", "generator": __version__,
                   "seed": seed, "size": size, "count": count, "splits": counts,
                   "recipes_only": recipes_only, "manifest_sha256": manifest_hash.hexdigest(),
                   "environment": {"python": platform.python_version(), "numpy": np.__version__, "pillow": PIL.__version__}}
        if maps:
            summary["maps"] = True
        (stage / "batch.json").write_bytes(json_bytes(summary) + b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return summary
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def replay(manifest, index, output):
    if index < 0:
        raise ValueError("index must be nonnegative")
    with Path(manifest).open("r", encoding="utf-8") as stream:
        for i, line in enumerate(stream):
            if i != index:
                continue
            row = json.loads(line)
            recipe = row["recipe"]
            if row["schema"] != "A7_DATASET_SAMPLE_V1" or digest(json_bytes(recipe)) != row["id"]:
                raise ValueError("recipe identity mismatch")
            if type(recipe["size"]) is not int or not 32 <= recipe["size"] <= 256:
                raise ValueError("invalid canvas")
            png, _ = render(recipe)
            if row["image_sha256"] is not None and digest(png) != row["image_sha256"]:
                raise ValueError("render hash mismatch")
            with Path(output).open("xb") as file:
                file.write(png)
            return
    raise IndexError(index)
