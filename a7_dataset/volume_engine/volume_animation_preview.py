"""Four-view animation export using the real volumetric CPU renderer."""
import argparse
import json
from pathlib import Path

from PIL import Image

from .volume_animation import clip_frames, validate_clip
from .volume_materials import ShadowMap, settings
from .volume_masks import groups, view_masks
from .volume_rig_spec import compile_rig
from .volumetric import DIRECTIONS, MAX_FRAME_SIZE, mesh, render


def _mask_manifest(recipe, spec):
    return {"contract": "A7_VOLUME_ANIMATION_MASKS_V1",
            "idEncoding": "R+256*G; B=0; 0=background",
            "supersample": 1,
            "objects": [{"code": i+1, "part": p["id"], "material": p["material"]}
                        for i, p in enumerate(recipe["parts"])],
            "groups": groups(recipe, spec),
            "directions": {d: [] for d in DIRECTIONS}}


def _save_frame_masks(output, direction, index, ids, masks):
    """Write native-resolution masks for exactly one beauty frame."""
    folder = output / "masks" / direction / f"{index:02}"
    folder.mkdir(parents=True)
    ids.save(folder / "part_ids.png")
    result = {"partIds": (folder / "part_ids.png").relative_to(output).as_posix()}
    for family, entries in masks.items():
        (folder / family).mkdir()
        result[family] = {}
        for name, image in entries.items():
            path = folder / family / (name + ".png")
            image.save(path)
            result[family][name] = path.relative_to(output).as_posix()
    return result


def export_clip(recipe, triangles, rig, clip, output, size=112, *, mask_spec=None):
    validate_clip(clip, rig)
    if type(size) is not int or not 32 <= size <= MAX_FRAME_SIZE:
        raise ValueError(f"Expected size 32..{MAX_FRAME_SIZE}")
    mask_result = _mask_manifest(recipe, mask_spec) if mask_spec is not None else None
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Expected empty output directory")
    output.mkdir(parents=True, exist_ok=True)
    count = clip["frameCount"]
    duration = clip["frameDurationMs"]
    views = {d: [] for d in DIRECTIONS}
    sheet = Image.new("RGBA", (size*count, size*4))
    reviews = []
    review_size = min(size, 256)
    _, light, _, _, _, shadows = settings(recipe)
    for index, posed in enumerate(clip_frames(triangles, rig, clip)):
        shadow = ShadowMap(posed, light) if shadows else None
        board = Image.new("RGB", (review_size*2, review_size*2), (82, 100, 84))
        for row, direction in enumerate(DIRECTIONS):
            if mask_result is None:
                image = render(recipe, posed, direction, size, shadow_map=shadow)
            else:
                image, ids, masks = view_masks(recipe, posed, mask_spec, direction, size,
                                                shadow_map=shadow)
            if not image.getbbox():
                raise ValueError("Animation frame is empty")
            name = f"{direction}_{index:02}.png"
            image.save(output/name)
            views[direction].append(name)
            if mask_result is not None:
                entry = _save_frame_masks(output, direction, index, ids, masks)
                entry.update(frameIndex=index, beauty=name)
                mask_result["directions"][direction].append(entry)
            sheet.paste(image, (index*size, row*size))
            tile = image if review_size == size else image.resize(
                (review_size, review_size), Image.Resampling.NEAREST)
            board.paste(tile, ((row % 2) * review_size, (row // 2) * review_size), tile)
        reviews.append(board.resize((review_size*6,review_size*6), Image.Resampling.NEAREST))
    sheet.save(output/"spritesheet.png")
    options = {"loop": 0} if clip["loop"] else {}
    reviews[0].save(output/"overview.gif", save_all=True, append_images=reviews[1:],
                    duration=duration, disposal=2, optimize=False, **options)
    result = {"contract": "A7_VOLUME_ANIMATION_PREVIEW_V1", "id": clip["id"],
              "loop": clip["loop"], "frameCount": count, "frameDurationMs": duration,
              "size": size, "directions": views, "rowOrder": list(DIRECTIONS),
              "spritesheet": "spritesheet.png", "overview": "overview.gif",
              "artApproved": False, "runtimePromotion": False}
    if mask_result is not None:
        result["masks"] = mask_result
    (output/"animation.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    return result


def run(recipe, clips, output, size=112, *, mask_spec=None):
    triangles = mesh(recipe)
    if "rig" not in recipe:
        raise ValueError("Animation export requires an explicit A7_VOLUME_RIG_V1 rig")
    rig = compile_rig(recipe["rig"], {name for name, _, _ in triangles})
    if not isinstance(clips, list) or not 1 <= len(clips) <= 8:
        raise ValueError("Expected 1..8 animation clips")
    for clip in clips:
        validate_clip(clip, rig)
    if len({c["id"] for c in clips}) != len(clips):
        raise ValueError("Duplicate animation ID")
    if mask_spec is not None:
        groups(recipe, mask_spec)  # Reject invalid specifications before any output.
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Expected empty output directory")
    return [export_clip(recipe, triangles, rig, c, output/c["id"], size,
                        mask_spec=mask_spec) for c in clips]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe", required=True, type=Path)
    parser.add_argument("--clips", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--size", type=int, default=112)
    parser.add_argument("--mask-spec", type=Path, help="Optional semantic mask specification")
    args = parser.parse_args()
    recipe = json.loads(args.recipe.read_text(encoding="utf-8"))
    clips = json.loads(args.clips.read_text(encoding="utf-8"))
    if isinstance(clips, dict):
        clips = [clips]
    spec = (json.loads(args.mask_spec.read_text(encoding="utf-8"))
            if args.mask_spec is not None else None)
    if args.mask_spec is not None and not isinstance(spec, dict):
        raise ValueError("Expected mask specification object")
    print(json.dumps(run(recipe, clips, args.output, args.size, mask_spec=spec), indent=2))


if __name__ == "__main__":
    main()
