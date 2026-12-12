"""Deterministic question/action examples from original fantasy staff recipes."""
from . import geometry_fantasy_staffs as staffs
from .foundation_geometry import FLAGS, canonical, digest, require

REQUEST = "A7_STAFF_EDIT_REQUEST_V1"
ROW = "A7_STAFF_EDIT_EXAMPLE_V1"
FAMILIES = staffs.FAMILIES
SHARD_SPLITS = ("train", "validation", "test")
CROWNS_BY_SPLIT = {
    "train": {"diamond", "fork", "leaf"},
    "validation": {"star"},
    "test": {"crown"},
}
QUESTION = ("Alinhe o ornamento ao centro da haste e ajuste ao tamanho solicitado. "
            "Não altere a haste ou a coroa. Se já estiver correto, não edite.")


def shard_families(split):
    return tuple(f for f in FAMILIES if staffs.PROFILES[f][0] in CROWNS_BY_SPLIT[split])


def config(spec):
    seed_keys = tuple(s + "_seeds" for s in SHARD_SPLITS)
    require(isinstance(spec, dict)
            and set(spec) == {"schema", "per_family_per_seed", *seed_keys}
            and spec["schema"] == REQUEST, "invalid staff edit request")
    seen = set()
    for k in seed_keys:
        values = spec[k]
        require(isinstance(values, list) and values
                and all(type(x) is int for x in values), "invalid staff edit seed groups")
        require(len(set(values)) == len(values) and not (set(values) & seen),
                "staff edit seed leakage")
        seen.update(values)
    count = spec["per_family_per_seed"]
    require(type(count) is int and count > 0, "invalid staff edit count")
    return spec


def diamond(cx, cy, rx, ry):
    return [[cx, cy-ry], [cx+rx, cy], [cx, cy+ry], [cx-rx, cy]]


def geometry(points):
    require(isinstance(points, list) and len(points) == 4
            and all(isinstance(p, list) and len(p) == 2
                    and all(type(v) is int for v in p) for p in points),
            "expected integer diamond")
    cx = points[0][0]
    cy = points[1][1]
    rx = points[1][0] - cx
    ry = cy - points[0][1]
    require(rx > 0 and ry > 0 and points == diamond(cx, cy, rx, ry),
            "expected canonical diamond")
    return cx, cy, rx, ry


def apply_edit(points, edit):
    """Replay the exact proposed action; reject unknown fields."""
    cx, cy, rx, ry = geometry(points)
    require(isinstance(edit, dict) and edit.get("part") == "ornament",
            "only ornament edits supported")
    keys = {"part", "operation"}
    operation = edit.get("operation")
    if operation == "keep" and set(edit) == keys:
        return points
    if operation == "translate" and set(edit) == keys | {"delta_grid"}:
        delta = edit["delta_grid"]
        require(isinstance(delta, list) and len(delta) == 2
                and all(type(v) is int for v in delta) and any(delta),
                "invalid or redundant translation")
        return diamond(cx + delta[0], cy + delta[1], rx, ry)
    if operation == "resize" and set(edit) == keys | {"half_extents_grid"}:
        extent = edit["half_extents_grid"]
        require(isinstance(extent, list) and len(extent) == 2
                and all(type(v) is int and v > 0 for v in extent)
                and extent != [rx, ry], "invalid or redundant extents")
        return diamond(cx, cy, *extent)
    raise ValueError("unsupported ornament edit")


def make(family, group, index):
    base = staffs.make(family, group, index)
    source = base["input"]
    crown, shaft = source["crown_grid"], source["shaft_grid"]
    (left, top), (right, bottom) = shaft[0], shaft[2]
    w, h = right-left, bottom-top
    cx, cy = (left+right)//2, top+h//3
    rx, ry = w//5, h//16
    phase = int(digest(canonical([REQUEST, family, group]))[:8], 16)
    variant = (index+phase) % 3
    edit = {"part": "ornament"}
    if variant == 0:
        dx = (-1 if (index//3 + phase) % 2 else 1)*(w//8)
        dy = h//15
        initial = diamond(cx+dx, cy-dy, rx, ry)
        edit.update(operation="translate", delta_grid=[-dx, dy])
    elif variant == 1:
        scale = -1 if (index//3 + phase) % 2 else 1
        initial = diamond(cx, cy, rx+scale*(rx//3), ry+scale*(ry//4))
        edit.update(operation="resize", half_extents_grid=[rx, ry])
    else:
        initial = diamond(cx, cy, rx, ry)
        edit.update(operation="keep")
    corrected = apply_edit(initial, edit)
    require(geometry(corrected)==(cx,cy,rx,ry),"edit did not satisfy goal")
    # Both states use the existing staff validator. This V1 corpus fixes a
    # measurable editing brief, not an artistic preference and not image QA.
    staffs.construct(crown, shaft, initial)
    staffs.construct(crown, shaft, corrected)
    q = {"question": QUESTION, "grid": source["grid"],
         "recipe": {"crown_grid": crown, "shaft_grid": shaft, "ornament_grid": initial},
         "goal": {"anchor": "shaft_center_at_one_third",
                  "half_extents_grid": [rx, ry], "locked_parts": ["crown", "shaft"]}}
    target = {"edit": edit, "ornament_grid": corrected}
    return {"schema": ROW, "sample_id": digest(canonical({"input": q, "target": target})),
            "input": q, "target": target,
            "provenance": {"base_sample_id": base["sample_id"], "family": family,
                           "crown_topology": staffs.PROFILES[family][0],
                           "seed_group": group, "index": index,
                           "verification": "exact_procedural_geometry"},
            **FLAGS}
