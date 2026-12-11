"""Four-view animation export using the real volumetric CPU renderer."""
import argparse
import json
from pathlib import Path

from PIL import Image

from .volume_animation import clip_frames, validate_clip
from .volume_materials import ShadowMap, settings
from .volume_rig_spec import compile_rig
from .volumetric import DIRECTIONS, MAX_FRAME_SIZE, mesh, render


def export_clip(recipe, triangles, rig, clip, output, size=112):
    validate_clip(clip, rig)
    if type(size) is not int or not 32 <= size <= MAX_FRAME_SIZE:
        raise ValueError(f"Expected size 32..{MAX_FRAME_SIZE}")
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
            image = render(recipe, posed, direction, size, shadow_map=shadow)
            if not image.getbbox():
                raise ValueError("Animation frame is empty")
            name = f"{direction}_{index:02}.png"
            image.save(output/name)
            views[direction].append(name)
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
    (output/"animation.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    return result


def run(recipe, clips, output, size=112):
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
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Expected empty output directory")
    return [export_clip(recipe, triangles, rig, c, output/c["id"], size) for c in clips]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe", required=True, type=Path)
    parser.add_argument("--clips", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--size", type=int, default=112)
    args = parser.parse_args()
    recipe = json.loads(args.recipe.read_text(encoding="utf-8"))
    clips = json.loads(args.clips.read_text(encoding="utf-8"))
    if isinstance(clips, dict):
        clips = [clips]
    print(json.dumps(run(recipe, clips, args.output, args.size), indent=2))


if __name__ == "__main__":
    main()
