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
from .geometry import PROFILES
from .render import render
from .maps import supervision_maps
from .materials import MATERIALS, apply_material
from .composition import object_recipe
from .structures import variant_recipe, VARIANTS
from .diverse_objects import diverse_recipe, LAYOUTS, PROFILE as DIVERSE_PROFILE

def digest(data):
    return hashlib.sha256(data).hexdigest()

def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def recipe_for(seed, index, size, profile="classic", materials=False):
    families = PROFILES.get(profile)
    if families is None:
        raise ValueError("unknown geometry profile")
    family = tuple(families)[index % len(families)]
    local = int(digest(f"{seed}:{index}:{family}".encode())[:16], 16)
    if profile in ("objects", "objects-v2", DIVERSE_PROFILE):
        if materials or not 64 <= size <= 256:
            raise ValueError("objects require size 64..256; materials are built in")
        if profile == DIVERSE_PROFILE:
            local = int(digest(f"{DIVERSE_PROFILE}:{seed}:{index}:{family}".encode())[:16], 16)
            variant = VARIANTS[(index // len(families)) % len(VARIANTS)]
            layout = LAYOUTS[(index // (len(families)*len(VARIANTS))) % len(LAYOUTS)]
            return local, diverse_recipe(family, local, size, variant, layout)
        if profile == "objects-v2":
            local = int(digest(f"objects-v2:{seed}:{index}:{family}".encode())[:16], 16)
            variant = VARIANTS[(index // len(families)) % len(VARIANTS)]
            return local, variant_recipe(family, local, size, variant)
        return local, object_recipe(family, local, size)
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
    if materials:
        name = tuple(MATERIALS)[(index // len(families)) % len(MATERIALS)]
        material_seed = int(digest(f"material-v1:{local}".encode())[:16], 16)
        recipe = apply_material(recipe, name, material_seed)
    return local, recipe

def generate(output, count, seed, size, recipes_only=False, maps=False, profile="classic", materials=False, progress=None):
    families = PROFILES.get(profile)
    if families is None:
        raise ValueError("unknown geometry profile")
    if maps and recipes_only:
        raise ValueError('maps require images')
    if profile in ("objects", "objects-v2", DIVERSE_PROFILE) and (materials or not 64 <= size <= 256):
        raise ValueError("objects require size 64..256; materials are built in")
    minimum = len(families) * (len(MATERIALS) if materials else 1)
    if profile in ("objects-v2", DIVERSE_PROFILE):
        minimum *= len(VARIANTS)
    if profile == DIVERSE_PROFILE:
        minimum *= len(LAYOUTS)
    if not minimum <= count <= 100000 or not 32 <= size <= 256:
        raise ValueError(f"count {minimum}..100000; size 32..256")
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".a7-", dir=output.parent))
    seen_recipes, seen_images = set(), set()
    counts = {"train": 0, "validation": 0, "test": 0}
    family_counts = dict.fromkeys(families, 0)
    material_counts = dict.fromkeys(MATERIALS, 0)
    try:
        if not recipes_only:
            (stage / "images").mkdir()
        if maps:
            (stage / "maps").mkdir()
        manifest = stage / "manifest.jsonl"
        manifest_hash = hashlib.sha256()
        with manifest.open("wb") as stream:
            for i in range(count):
                local, recipe = recipe_for(seed, i, size, profile, materials)
                key = digest(json_bytes(recipe))
                if key in seen_recipes:
                    raise ValueError("duplicate recipe")
                seen_recipes.add(key)
                family = recipe["formula"]
                split = families[family]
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
                    "description": (f"{family} composed of " + ", ".join(p["id"] for p in recipe["parts"])
                                    if profile in ("objects", "objects-v2", DIVERSE_PROFILE) else
                                    f"{family} relief, radii {recipe['rx']:.3f}/{recipe['ry']:.3f}, depth {recipe['depth']:.3f}, RGB {recipe['color']}, directional lighting"),
                    "provenance": {"source": "original_analytic_formula", "generator": __version__},
                    "image": name, "image_sha256": sha,
                }
                if profile in ("objects-v2", DIVERSE_PROFILE):
                    row["description"] += f", {recipe['variant']} structure"
                if materials:
                    name = recipe["material"]["name"]
                    row["description"] += f", {name} procedural material"
                    material_counts[name] += 1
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
                family_counts[family] += 1
                if progress is not None:
                    progress(i+1,count)
        summary = {"schema": "A7_DATASET_BATCH_V1", "generator": __version__,
                   "seed": seed, "size": size, "count": count, "splits": counts,
                   "recipes_only": recipes_only, "manifest_sha256": manifest_hash.hexdigest(),
                   "environment": {"python": platform.python_version(), "numpy": np.__version__, "pillow": PIL.__version__}}
        if profile != "classic":
            summary["profile"] = profile
            summary["families"] = family_counts
        if materials:
            summary["materials"] = material_counts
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
