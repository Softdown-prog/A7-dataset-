"""Compare procedural clip revisions with real four-direction renders and pose metrics."""
import argparse
import json
import math
from pathlib import Path
import time

from PIL import Image, ImageDraw

from .volume_animation import clip_samples, validate_clip
from .volume_animation_diagnostics import (
    AnimationSample, ContactMeasurement, JointBend, diagnose_animation,
)
from .volume_animation_preview import export_clip
from .volume_color_depth import rgb565
from .volume_rig_spec import compile_rig
from .volumetric import MAX_FRAME_SIZE, mesh

DEFAULT_BUDGET_BYTES = 1_000_000


def _foot_positions(triangles, supported_parts):
    vertices = {part: set() for part in supported_parts}
    for part, _, points in triangles:
        if part in vertices:
            vertices[part].update(points)
    positions = {}
    for part, points in vertices.items():
        ordered = sorted(points)
        positions[part] = (math.fsum(point[0] for point in ordered) / len(ordered),
                           math.fsum(point[1] for point in ordered) / len(ordered),
                           min(point[2] for point in ordered))
    return positions


def _measurements(poses, support_schedule, loop):
    positions = [_foot_positions(pose.triangles,
                                 {name for name, weight in weights.items() if weight >= 1 - 1e-9})
                 for pose, weights in zip(poses, support_schedule, strict=True)]
    active_anchors = {}
    measurements = []
    for pose, planted in zip(poses, positions, strict=True):
        active_anchors = {name: active_anchors.get(name, position)
                          for name, position in planted.items()}
        feet = {name: ContactMeasurement(position, active_anchors[name])
                for name, position in planted.items()}
        measurements.append(AnimationSample(pose.time, pose.triangles, pose.joints, feet,
                                            pose.equipment_contacts, pose.foot_residuals))
    if loop:
        # Both sides of a wraparound stance must share the same drift reference.
        # The explicit phase-one sample is separate from exported frame indices.
        for name, first in measurements[0].feet.items():
            for sample in reversed(measurements[1:]):
                if name not in sample.feet:
                    break
                sample.feet[name] = ContactMeasurement(sample.feet[name].position, first.target)
    return measurements


def _measure(poses, rig, clip, schedule, bends):
    rest = {name: joint.pivot for name, joint in rig.joints.items()}
    segments = [(joint.parent, name) for name, joint in rig.joints.items() if joint.parent]
    samples = _measurements(poses, schedule, clip["loop"])
    endpoint = samples.pop() if clip["loop"] else None
    report = diagnose_animation(samples, rest_joints=rest, segments=segments, bends=bends,
                                loop=clip["loop"], endpoint=endpoint)
    report["ankleTargetSamples"] = sum(len(sample.feet.keys() & sample.foot_residuals.keys())
                                       for sample in samples)
    if not report["ankleTargetSamples"]:
        report["metrics"]["footTargetError"] = None
    report["supportPartsByFrame"] = [sorted(sample.feet) for sample in samples]
    ground = set(clip["groundParts"])
    report["groundClearanceByFrame"] = [
        min(point[2] for part, _, points in sample.triangles if part in ground for point in points)
        for sample in samples
    ]
    return report


def _bends(rig):
    bends = []
    for chain in rig.ik_chains.values():
        names = chain.joints
        triplets = zip(names[:-2], names[1:-1], names[2:], chain.limits, strict=True)
        bends.extend(JointBend(parent, joint, child, *limit)
                     for parent, joint, child, limit in triplets if limit is not None)
    return bends


def _write_board(before, after, manifests, output):
    count = manifests[0]["frameCount"]
    size = manifests[0]["size"]
    tile = min(size, 96)
    label_space = 84
    board = Image.new("RGB", (label_space + tile * count, 22 + tile * 8), (38, 47, 50))
    draw = ImageDraw.Draw(board)
    for col in range(count):
        draw.text((label_space + col * tile + 4, 5), f"{col + 1:02}", fill="white")
    for variant, (path, manifest) in enumerate(zip((before, after), manifests, strict=True)):
        with Image.open(path) as sheet:
            for row, direction in enumerate(manifest["rowOrder"]):
                top = 22 + (variant * 4 + row) * tile
                label = "Antes" if variant == 0 else "Depois"
                draw.text((6, top + 3), f"{label}\n{direction}", fill="white")
                for col in range(count):
                    frame = sheet.crop((col * size, row * size,
                                        (col + 1) * size, (row + 1) * size))
                    if tile != size:
                        frame = frame.resize((tile, tile), Image.Resampling.NEAREST)
                    board.paste(frame, (label_space + col * tile, top), frame)
    board.save(output)


def _by_id(clips):
    if not isinstance(clips, list) or not 1 <= len(clips) <= 8:
        raise ValueError("Expected 1..8 animation clips")
    indexed = {clip["id"]: clip for clip in clips}
    if not indexed or len(indexed) != len(clips):
        raise ValueError("Expected unique clip IDs")
    return indexed


def compare_animations(before_recipe, before_clips, after_recipe, after_clips, output, size=96):
    """Write paired atlases, a PNG review board per clip and a JSON metrics report."""
    if type(size) is not int or not 32 <= size <= MAX_FRAME_SIZE:
        raise ValueError(f"Expected size 32..{MAX_FRAME_SIZE}")
    before_index, after_index = _by_id(before_clips), _by_id(after_clips)
    if before_index.keys() != after_index.keys():
        raise ValueError("Expected matching clip IDs")
    for clip_id in before_index:
        if any(before_index[clip_id][field] != after_index[clip_id][field]
               for field in ("loop", "frameCount", "frameDurationMs")):
            raise ValueError(f"Expected matching timelines for {clip_id}")
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Expected empty output directory")
    before_mesh, after_mesh = mesh(before_recipe), mesh(after_recipe)
    if "rig" not in before_recipe or "rig" not in after_recipe:
        raise ValueError("Comparison requires explicit rigs")
    before_parts = {name for name, _, _ in before_mesh}
    after_parts = {name for name, _, _ in after_mesh}
    before_rig = compile_rig(before_recipe["rig"], before_parts)
    after_rig = compile_rig(after_recipe["rig"], after_parts)
    for clip_id, before in before_index.items():
        after = after_index[clip_id]
        validate_clip(before, before_rig)
        validate_clip(after, after_rig)
        if not set(after["groundParts"]) <= before_parts:
            raise ValueError(f"Candidate ground parts missing in baseline: {clip_id}")
    before_identity = [(part, material, len(points)) for part, material, points in before_mesh]
    after_identity = [(part, material, len(points)) for part, material, points in after_mesh]
    report = {"artApproved": False, "runtimePromotion": False,
              "frameSize": size, "budgetBytes": DEFAULT_BUDGET_BYTES,
              "partMaterialTopologyPreserved": before_identity == after_identity,
              "coordinateSpace": "exported in-place mesh",
              "supportSchedule": "candidate full contacts, applied to both variants", "clips": {}}
    for clip_id, before in before_index.items():
        after = after_index[clip_id]
        variants = (
            ("before", before_recipe, before_mesh, before_rig, before),
            ("after", after_recipe, after_mesh, after_rig, after),
        )
        sampled = []
        times = []
        for _, _, triangles, rig, clip in variants:
            started = time.process_time_ns()
            sampled.append(list(clip_samples(triangles, rig, clip, include_endpoint=clip["loop"])))
            times.append((time.process_time_ns() - started) / 1e6)
        schedule = [pose.foot_contacts for pose in sampled[1]]
        limits = _bends(after_rig)
        assets = {}
        manifests = []
        folder = output / clip_id
        for (label, recipe, triangles, rig, clip), poses, milliseconds in zip(
                variants, sampled, times, strict=True):
            comparable_bends = [bend for bend in limits
                                if {bend.parent, bend.joint, bend.child} <= rig.joints.keys()]
            metrics = _measure(poses, rig, clip, schedule, comparable_bends)
            metrics["cycleTravel"] = clip.get("footIK", {}).get("cycleTravel", [0, 0, 0])
            metrics["sampleCpuMs"] = milliseconds
            started = time.process_time_ns()
            manifests.append(export_clip(recipe, triangles, rig, clip, folder / label, size))
            metrics["exportCpuMs"] = (time.process_time_ns() - started) / 1e6
            atlas = folder / label / "spritesheet.png"
            reduced = folder / label / "rgb565.png"
            with Image.open(atlas) as sheet:
                rgb565(sheet).save(reduced, optimize=True)
            metrics["rgbaBytes"] = atlas.stat().st_size
            metrics["rgb565Bytes"] = reduced.stat().st_size
            metrics["withinDefaultBudget"] = metrics["rgb565Bytes"] <= DEFAULT_BUDGET_BYTES
            metrics["rgbaWithinDefaultBudget"] = metrics["rgbaBytes"] <= DEFAULT_BUDGET_BYTES
            assets[label] = metrics
        _write_board(folder / "before/spritesheet.png", folder / "after/spritesheet.png",
                     manifests, folder / "comparison.png")
        report["clips"][clip_id] = assets
    (output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for variant in ("before", "after"):
        parser.add_argument(f"--{variant}-recipe", type=Path, required=True)
        parser.add_argument(f"--{variant}-clips", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--size", type=int, default=96)
    args = parser.parse_args()

    def load(path):
        return json.loads(path.read_text(encoding="utf-8"))

    def load_clips(path):
        clips = load(path)
        return [clips] if isinstance(clips, dict) else clips

    compare_animations(load(args.before_recipe), load_clips(args.before_clips),
                       load(args.after_recipe), load_clips(args.after_clips), args.output, args.size)


if __name__ == "__main__":
    main()
