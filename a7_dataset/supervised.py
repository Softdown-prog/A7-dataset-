"""Export original conditional drawing examples without training a model."""
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile

from .audit import rows, read_small, MAX_ROWS
from .batch import digest, json_bytes, recipe_for

SPLITS = ("train", "validation", "test")
NAMES = {
    "ellipsoid": "domo elipsoidal", "capsule": "cápsula",
    "bevel": "placa chanfrada", "cone": "cone", "ring": "anel",
    "diamond": "losango", "hexagon": "hexágono", "cross": "cruz",
    "scallop": "contorno lobado", "crescent": "crescente",
    "sword": "espada", "shield": "escudo", "tree": "árvore",
    "house": "casa", "chest": "baú", "tower": "torre",
}
MATERIAL_NAMES = {"wood": "madeira", "metal": "metal", "stone": "pedra",
                  "leather": "couro", "fabric": "tecido"}

def condition(recipe):
    """Describe requested properties, not the full solution or hidden seed."""
    family = recipe["formula"]
    attrs = {"category": family, "canvas": recipe["size"]}
    text = f"Crie um asset 2D de {NAMES[family]} com relevo e fundo transparente, em {recipe['size']} px."
    if "parts" in recipe:
        attrs["kind"] = "composition"
        if "variant" in recipe:
            attrs["variant"] = recipe["variant"]
            variant = "padrão" if recipe["variant"] == "standard" else "alternativa"
            text += f" Use a estrutura {variant}."
        # Only material roles requested; positions and shapes are targets.
        roles = sorted({p["primitive"]["material"]["name"] for p in recipe["parts"]})
        attrs["materials"] = roles
        text += " Materiais: " + ", ".join(MATERIAL_NAMES[m] for m in roles) + "."
    else:
        attrs["kind"] = "primitive"
        aspect = recipe["rx"] / recipe["ry"]
        attrs["aspect"] = "wide" if aspect > 1.2 else "tall" if aspect < .8 else "balanced"
        attrs["relief"] = "low" if recipe["depth"] < .23 else "high" if recipe["depth"] > .35 else "medium"
        attrs["color"] = recipe["color"]
        aspect_names = {"wide": "largo", "tall": "alto", "balanced": "equilibrado"}
        relief_names = {"low": "baixo", "medium": "médio", "high": "alto"}
        text += (f" Formato {aspect_names[attrs['aspect']]}, relevo {relief_names[attrs['relief']]},"
                 f" cor RGB {', '.join(map(str, attrs['color']))}.")
        if "material" in recipe:
            name = recipe["material"]["name"]
            attrs["material"] = name
            text += f" Aparência de {MATERIAL_NAMES[name]}."
    return {"language": "pt-BR", "instruction": text, "attributes": attrs}

def export_supervised(batches, output, split_batches=None):
    """Check original generator lineage, audit payloads, and publish atomically.

    The source corpus must be local and trusted. Output contains no image
    bytes, filesystem paths, model weights, or secrets.
    """
    in_domain = split_batches is not None
    if in_domain:
        if batches or set(split_batches) != set(SPLITS) or not all(split_batches.values()):
            raise ValueError("explicit nonempty batches for each split required")
        sources = [(Path(root), split) for split in SPLITS for root in split_batches[split]]
    else:
        sources = [(Path(root), None) for root in batches]
    if not sources:
        raise ValueError("at least one batch required")
    # Group by original generator seed across profiles and resolutions.
    seed_groups = {}
    for root, assigned in sources:
        if in_domain:
            seed = json.loads(read_small(root / "batch.json"))["seed"]
            if type(seed) is not int:
                raise ValueError("invalid group seed")
            if seed_groups.setdefault(seed, assigned) != assigned:
                raise ValueError("generator seed group crosses splits")
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".a7-supervised-", dir=output.parent))
    hashes = {split: sha256() for split in SPLITS}
    counts = Counter(dict.fromkeys(SPLITS, 0))
    families = {split: Counter() for split in SPLITS}
    source_manifests, seen_ids, seen_pixels = [], set(), set()
    seen_families = {}
    total = 0
    try:
        with ExitStack() as stack:
            streams = {split: stack.enter_context((stage / f"{split}.jsonl").open("wb"))
                       for split in SPLITS}
            for root, assigned in sources:
                summary = json.loads(read_small(root / "batch.json"))
                source_hash = summary["manifest_sha256"]
                source_manifests.append(source_hash)
                for index, (row, rgba) in enumerate(rows(root)):
                    total += 1
                    if total > MAX_ROWS:
                        raise ValueError("corpus exceeds sample limit")
                    split, family, key = row["split"], row["family"], row["id"]
                    local, expected = recipe_for(summary["seed"], index, summary["size"],
                                                 summary.get("profile", "classic"), "materials" in summary)
                    if row["seed"] != local or json_bytes(row["recipe"]) != json_bytes(expected):
                        raise ValueError("sample differs from original formula schedule")
                    # Never move the official held-out families into this experiment.
                    if in_domain and split != "train":
                        continue
                    if in_domain:
                        split = assigned
                    if key in seen_ids:
                        raise ValueError("duplicate recipe across corpus")
                    seen_ids.add(key)
                    if rgba is not None:
                        pixel_key = (rgba.shape, digest(rgba.tobytes()))
                        if pixel_key in seen_pixels:
                            raise ValueError("duplicate pixels across corpus")
                        seen_pixels.add(pixel_key)
                    if not in_domain and seen_families.setdefault(family, split) != split:
                        raise ValueError("family crosses splits")
                    record = {
                        "schema": "A7_SUPERVISED_DRAW_V1",
                        "sample_id": key, "split": split,
                        "input": condition(expected), "target": {"recipe": expected},
                        "provenance": {"manifest_sha256": source_hash, "sample_id": key,
                                       "image_sha256": row["image_sha256"]},
                    }
                    if in_domain:
                        record["provenance"]["generator_seed_group"] = summary["seed"]
                    line = json_bytes(record) + b"\n"
                    streams[split].write(line)
                    hashes[split].update(line)
                    counts[split] += 1
                    families[split][family] += 1
            if not all(counts[s] for s in SPLITS):
                raise ValueError("all three splits must be nonempty")
        if in_domain and any(set(families[s]) != set(families["train"]) for s in SPLITS):
            raise ValueError("in-domain categories must match across splits")
        metadata = {"schema": "A7_SUPERVISED_CORPUS_V1",
                    "source_manifests": source_manifests, "count": total,
                    "splits": {s: {"count": counts[s], "sha256": hashes[s].hexdigest(),
                                    "families": dict(families[s])} for s in SPLITS},
                    "art_approved": False, "training_approved": False,
                    "evaluation": "seed_group_in_domain" if in_domain else "family_ood", "language": "pt-BR"}
        if in_domain:
            metadata["seed_groups"] = {s: sorted(k for k, v in seed_groups.items() if v == s) for s in SPLITS}
            metadata["count"] = sum(counts.values())
        (stage / "corpus.json").write_bytes(json_bytes(metadata) + b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return metadata
    finally:
        if stage.exists():
            shutil.rmtree(stage)
