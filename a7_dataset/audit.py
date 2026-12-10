"""Read-only audit of synthetic batches; candidate similarity is not proof."""
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from .batch import digest, json_bytes
from .geometry import PROFILES, EXTENDED_SPLITS, OBJECT_SPLITS
from .composition import validate_object, assemble
from .diverse_objects import PROFILE as DIVERSE_PROFILE
from .materials import MATERIALS, validate_material

MAX_FILE = 4 * 1024 * 1024
MAX_ROWS = 200000
MAX_EXAMPLES = 20

def read_small(path):
    with path.open("rb") as stream:
        data = stream.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise ValueError(f"file too large: {path}")
    return data

def asset(root, relative, expected, checksum):
    if relative != expected:
        raise ValueError("unexpected asset path")
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("asset escapes batch")
    raw = read_small(path)
    if digest(raw) != checksum:
        raise ValueError(f"asset hash mismatch: {path}")
    return raw

def load_image(raw, size, kind):
    with Image.open(BytesIO(raw)) as image:
        if image.format != "PNG" or image.size != (size, size):
            raise ValueError("unexpected PNG dimensions or format")
        modes = {"image": ("RGBA",), "mask": ("L",),
                 "normal": ("RGBA",), "depth": ("I;16", "I"), "parts": ("L",)}
        if image.mode not in modes[kind]:
            raise ValueError("unexpected PNG mode")
        return np.array(image)

def rows(root):
    root = Path(root)
    summary = json.loads(read_small(root / "batch.json"))
    if summary["schema"] != "A7_DATASET_BATCH_V1":
        raise ValueError("unknown batch schema")
    size = summary["size"]
    count = summary["count"]
    if type(size) is not int or not 32 <= size <= 256 or type(count) is not int or not 5 <= count <= 100000:
        raise ValueError("invalid batch bounds")
    profile = summary.get("profile", "classic")
    families = PROFILES.get(profile)
    if families is None:
        raise ValueError("unknown profile")
    splits, observed, material_counts = Counter(), Counter(), Counter()
    manifest_hash = sha256()
    total = 0
    with (root / "manifest.jsonl").open("rb") as stream:
        while line := stream.readline(65537):
            total += 1
            if len(line) > 65536 or total > count:
                raise ValueError("manifest exceeds bounds")
            manifest_hash.update(line)
            row = json.loads(line)
            key, recipe, family = row["id"], row["recipe"], row["family"]
            if (row["schema"] != "A7_DATASET_SAMPLE_V1" or key != digest(json_bytes(recipe))
                    or recipe["size"] != size or recipe["formula"] != family
                    or family not in families or row["split"] != families[family]
                    or row["provenance"]["source"] != "original_analytic_formula"):
                raise ValueError("invalid sample identity or split")
            if profile in ("objects", "objects-v2", DIVERSE_PROFILE):
                validate_object(recipe)
                if recipe["version"] != (2 if profile in ("objects-v2", DIVERSE_PROFILE) else 1):
                    raise ValueError("object version/profile mismatch")
                if profile in ("objects-v2", DIVERSE_PROFILE):
                    assemble(recipe)
            elif "parts" in recipe:
                raise ValueError("unexpected composition")
            if ("materials" in summary) != ("material" in recipe):
                raise ValueError("material presence mismatch")
            if "material" in recipe:
                material_counts[validate_material(recipe)["name"]] += 1
            rgba = None
            if summary["recipes_only"]:
                if row["image"] is not None or row["image_sha256"] is not None or "maps" in row:
                    raise ValueError("unexpected assets in recipes-only batch")
            else:
                raw = asset(root, row["image"], f"images/{key}.png", row["image_sha256"])
                rgba = load_image(raw, size, "image")
                mask = rgba[..., 3]
                if (not np.any(mask) or np.any((mask != 0) & (mask != 255))
                        or np.any(rgba[mask == 0] != 0)):
                    raise ValueError("invalid transparency")
                if summary.get("maps", False) != ("maps" in row):
                    raise ValueError("map presence mismatch")
                if "maps" in row:
                    expected_maps = {"mask", "depth", "normal"} | ({"parts"} if profile in ("objects", "objects-v2", DIVERSE_PROFILE) else set())
                    if set(row["maps"]) != expected_maps:
                        raise ValueError("incomplete map set")
                    for kind, item in row["maps"].items():
                        raw = asset(root, item["path"], f"maps/{key}-{kind}.png", item["sha256"])
                        arr = load_image(raw, size, kind)
                        if kind == "parts" and (not np.array_equal(arr > 0, mask > 0) or set(np.unique(arr[mask > 0])) != set(range(1, len(recipe["parts"]) + 1))):
                            raise ValueError("invalid visible part labels")
                        if kind == "mask" and not np.array_equal(arr, mask):
                            raise ValueError("mask differs from alpha")
                        if kind == "normal" and (not np.array_equal(arr[..., 3], mask) or np.any(arr[mask == 0])):
                            raise ValueError("normal transparency mismatch")
                        if kind == "depth" and (np.any(arr[mask == 0]) or arr.min() < 0 or arr.max() > 65535):
                            raise ValueError("invalid depth map")
            splits[row["split"]] += 1
            observed[family] += 1
            yield row, rgba
    if (total != count or manifest_hash.hexdigest() != summary["manifest_sha256"]
            or dict(splits) != summary["splits"]
            or ("families" in summary and dict(observed) != summary["families"])
            or ("materials" in summary and dict(material_counts) != summary["materials"])):
        raise ValueError("batch summary or manifest mismatch")

def signatures(rgba):
    # Fixed 8x8 coarse cells, quantized area and premultiplied RGB.
    # Same-bin collisions are review candidates, not a distance metric.
    size = rgba.shape[0]
    edges = np.linspace(0, size, 9, dtype=int)
    shape, appearance = [], []
    for y0, y1 in zip(edges, edges[1:]):
        for x0, x1 in zip(edges, edges[1:]):
            cell = rgba[y0:y1, x0:x1]
            area = cell[..., 3].mean() / 255
            shape.append(int(np.rint(area * 4)))
            appearance.extend(np.rint(cell[..., :3].mean(axis=(0, 1)) / 32).astype(int).tolist())
    return bytes(shape), bytes(shape + appearance)

def audit(batches):
    if not batches:
        raise ValueError("at least one batch required")
    exact, pixels, shapes, looks = {}, {}, {}, {}
    counts = Counter()
    families = Counter()
    materials = Counter()
    splits = Counter()
    examples = defaultdict(list)
    def register(index, key, kind, ref):
        if key in index:
            counts[kind] += 1
            previous, prior_splits = index[key]
            if ref["split"] not in prior_splits:
                counts[kind + "_cross_split"] += 1
                if len(examples[kind + "_cross_split"]) < MAX_EXAMPLES:
                    examples[kind + "_cross_split"].append([previous, ref])
            prior_splits.add(ref["split"])
            if len(examples[kind]) < MAX_EXAMPLES:
                examples[kind].append([previous, ref])
        else:
            index[key] = (ref, {ref["split"]})
    for batch_index, root in enumerate(batches):
        for row, rgba in rows(root):
            counts["samples"] += 1
            if counts["samples"] > MAX_ROWS:
                raise ValueError("audit limited to 200000 samples per invocation")
            ref = {"batch": batch_index, "id": row["id"], "family": row["family"], "split": row["split"]}
            families[row["family"]] += 1
            if "material" in row["recipe"]:
                materials[row["recipe"]["material"]["name"]] += 1
            splits[row["split"]] += 1
            register(exact, row["id"], "duplicate_recipe", ref)
            if rgba is not None:
                counts["images"] += 1
                key = (rgba.shape, digest(rgba.tobytes()))
                register(pixels, key, "duplicate_pixels", ref)
                shape, look = signatures(rgba)
                register(shapes, shape, "similar_shape", ref)
                register(looks, look, "similar_appearance", ref)
    names = ("duplicate_recipe", "duplicate_pixels", "similar_shape", "similar_appearance")
    for name in names:
        counts.setdefault(name, 0)
        counts.setdefault(name + "_cross_split", 0)
    counts.setdefault("images", 0)
    return {"schema": "A7_DATASET_AUDIT_V1", "batches": [str(p) for p in batches],
            "counts": dict(counts), "families": dict(families), "splits": dict(splits),
            "materials": dict(materials),
            "examples": dict(examples),
            "exact_duplicates_found": bool(counts["duplicate_recipe"] or counts["duplicate_pixels"]),
            "art_approved": False}

def review_sheet(root, output, per_family=3, by_material=False):
    if not 1 <= per_family <= 8:
        raise ValueError("per-family must be 1..8")
    chosen = defaultdict(list)
    for row, rgba in rows(root):
        key = row["recipe"].get("material", {}).get("name") if by_material else row["family"]
        if key is not None and rgba is not None and len(chosen[key]) < per_family:
            chosen[key].append(rgba)
    if not chosen:
        raise ValueError("no rendered images to review")
    tile, header, margin = 112, 20, 8
    sheet = Image.new("RGB", (margin * 2 + tile * per_family, margin * 2 + (header + tile) * len(chosen)), "#303840")
    draw = ImageDraw.Draw(sheet)
    all_families = {**EXTENDED_SPLITS, **OBJECT_SPLITS}
    order = tuple(MATERIALS if by_material else all_families)
    for index, family in enumerate(order):
        # Use only present families, in stable formula order.
        if family not in chosen:
            continue
        y = margin + sum(f in chosen for f in order[:index]) * (header + tile)
        label = family if by_material else f"{family} ({all_families[family]})"
        draw.text((margin, y), label, fill="white")
        for j, array in enumerate(chosen[family]):
            img = Image.fromarray(array)
            img.thumbnail((96, 96), Image.Resampling.NEAREST)
            x = margin + j * tile + (tile - img.width) // 2
            sheet.paste(img, (x, y + header + (tile - img.height) // 2), img)
    with Path(output).open("xb") as stream:
        sheet.save(stream, format="PNG")
