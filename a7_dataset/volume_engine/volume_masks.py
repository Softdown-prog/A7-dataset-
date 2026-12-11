"""Native depth-resolved masks and semantic object groups for downstream rendering."""
import argparse
import json
from pathlib import Path

from PIL import Image

from .volume_materials import settings, ShadowMap
from .volume_validation import fields, obj, array, fail, validate_recipe
from .volumetric import DIRECTIONS, mesh, render, export_obj

CONTRACT = "A7_VOLUME_MASK_SPEC_V1"


def _validate_partition(recipe, partition, family, maximum):
    path = "maskSpec." + family
    entries = obj(partition, path)
    if not 1 <= len(entries) <= maximum:
        fail(path, f"Expected 1..{maximum} groups")
    parts = {p["id"] for p in recipe["parts"]}
    assigned = set()
    for name, members in entries.items():
        if not isinstance(name, str) or not name.isascii() or not name.isidentifier():
            fail(path, "Expected ASCII group identifier")
        group_path = path + "." + name
        for member in array(members, group_path, 1, 256):
            if not isinstance(member, str) or member not in parts:
                fail(group_path, "Unknown part")
            if member in assigned:
                fail(group_path, "Part assigned more than once")
            assigned.add(member)
    if assigned != parts:
        fail(path, "Every part must be assigned exactly once")


def validate_spec(recipe, spec):
    validate_recipe(recipe)
    data = fields(spec, "maskSpec", {"contract", "slots"},
                  {"assetId", "regions", "equipmentSlots"})
    if data["contract"] != CONTRACT:
        fail("maskSpec.contract", "Unsupported mask contract")
    if "assetId" in data and (not recipe.get("assetId") or data["assetId"] != recipe["assetId"]):
        fail("maskSpec.assetId", "Must match recipe assetId")
    _validate_partition(recipe, data["slots"], "slots", 32)
    for family in ("regions", "equipmentSlots"):
        if family in data:
            _validate_partition(recipe, data[family], family, 64)
    return data


def groups(recipe, spec):
    validate_spec(recipe, spec)
    result = {"slots": spec["slots"],
              "materials": {name: [p["id"] for p in recipe["parts"] if p["material"] == name]
                            for name in recipe["materials"]
                            if any(p["material"] == name for p in recipe["parts"])}}
    for family in ("regions", "equipmentSlots"):
        if family in spec:
            result[family] = spec[family]
    return result


def view_masks(recipe, triangles, spec, direction, size=112, *, shadow_map=None):
    """One depth pass for beauty and masks; also accepts an already posed mesh."""
    grouped = groups(recipe, spec)
    beauty, ids = render(recipe, triangles, direction, size,
                         shadow_map=shadow_map, return_part_ids=True)
    owners = [r + 256*g for r,g,_ in ids.getdata()]
    codes = {part["id"]: index+1 for index,part in enumerate(recipe["parts"])}
    masks = {}
    for family, entries in grouped.items():
        masks[family] = {}
        for name, members in entries.items():
            selected = {codes[p] for p in members}
            image = Image.new("L", beauty.size)
            image.putdata([255 if code in selected else 0 for code in owners])
            masks[family][name] = image
    return beauty, ids, masks


def run(recipe, spec, output, size=112):
    grouped = groups(recipe, spec)
    if type(size) is not int or not 32 <= size <= 256:
        raise ValueError("Expected size 32..256")
    triangles = mesh(recipe)
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Expected empty output directory")
    output.mkdir(parents=True, exist_ok=True)
    _, light, _, _, _, shadows = settings(recipe)
    shadow = ShadowMap(triangles, light) if shadows else None
    manifest = {"contract": "A7_VOLUME_MASK_EXPORT_V1", "assetId": recipe.get("assetId"),
                "size": size, "camera": recipe["camera"], "supersample": 1,
                "idEncoding": "R+256*G; B=0; 0=background",
                "objects": [{"code": i+1, "part": p["id"], "material": p["material"]}
                            for i,p in enumerate(recipe["parts"])],
                "groups": grouped, "directions": {}, "mesh": "model.obj",
                "materialFile": "model.mtl", "artApproved": False,
                "runtimePromotion": False}
    for direction in DIRECTIONS:
        beauty, ids, masks = view_masks(recipe, triangles, spec, direction, size,
                                        shadow_map=shadow)
        folder = output/direction
        folder.mkdir()
        beauty.save(folder/"beauty.png")
        ids.save(folder/"part_ids.png")
        entry = {"beauty": f"{direction}/beauty.png", "partIds": f"{direction}/part_ids.png"}
        for family, entries in masks.items():
            (folder/family).mkdir()
            entry[family] = {}
            for name, image in entries.items():
                path = f"{direction}/{family}/{name}.png"
                image.save(output/path)
                entry[family][name] = path
        manifest["directions"][direction] = entry
    export_obj(recipe, triangles, output)
    (output/"masks.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe", required=True, type=Path)
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--size", type=int, default=112)
    args = parser.parse_args()
    recipe = json.loads(args.recipe.read_text(encoding="utf-8"))
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    print(json.dumps(run(recipe, spec, args.output, args.size), indent=2))


if __name__ == "__main__":
    main()
