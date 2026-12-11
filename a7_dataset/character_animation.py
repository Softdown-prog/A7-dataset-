"""Native procedural skeletal clips, adapted from Asset Forge V5.3.

Four authored projections, local FK, no neural model or external checkout.
Foot planting, IK and cloth dynamics are not solved by this module.
"""
import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
import re

from PIL import Image, ImageOps

from . import anatomy
from .anatomy_rig import forward_kinematics, extract_rig
from .character_appearance import appearance, render_sample, STYLE_FIELDS
from .composition import number
from .directional_batch import DIRECTIONS, inspect_job, semantic_hash
from .render import fields

JOB = "A7_CHARACTER_ANIMATION_JOB_V1"
RESULT = "A7_CHARACTER_ANIMATION_V1"

def rotations(base, overrides):
    if not isinstance(overrides, dict) or any(
        k not in anatomy.PARENTS or not number(v, -math.pi, math.pi)
        for k, v in overrides.items()
    ):
        raise ValueError("invalid keyframe rotations")
    return {k: overrides.get(k, base.get(k, 0.0)) for k in anatomy.PARENTS}

def sample(track, index, baseline):
    """Linear interpolation of authored local angles, not shortest-arc guessing."""
    for a, b in zip(track, track[1:]):
        if a["frame"] <= index <= b["frame"]:
            left = rotations(baseline, a["rotations"])
            right = rotations(baseline, b["rotations"])
            t = (index-a["frame"])/(b["frame"]-a["frame"])
            return {k: left[k]+(right[k]-left[k])*t for k in left}
    raise ValueError("frame outside authored track")

def prepare(job, expected):
    if (not isinstance(job, dict) or set(job) != {
        "contract", "clipId", "viewsJob", "viewsJobSha256", "frameCount",
        "frameDurationMs", "loop", "maxJointStepPx", "tracks"
    } or job["contract"] != JOB or semantic_hash(job) != expected
        or not isinstance(job["clipId"], str)
        or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", job["clipId"])):
        raise ValueError("invalid frozen animation job")
    source = job["viewsJob"]
    if semantic_hash(source) != job["viewsJobSha256"]:
        raise ValueError("directional job digest mismatch")
    inspect_job(source)
    n = job["frameCount"]
    if (type(n) is not int or not 2 <= n <= 16
        or type(job["frameDurationMs"]) is not int or not 20 <= job["frameDurationMs"] <= 2000
        or type(job["loop"]) is not bool
        or not number(job["maxJointStepPx"], .1, source["canvas"])):
        raise ValueError("invalid timing or transition limit")
    tracks = job["tracks"]
    if not isinstance(tracks, dict) or set(tracks) != set(DIRECTIONS):
        raise ValueError("four explicit tracks required")
    end = n if job["loop"] else n-1
    for d in DIRECTIONS:
        track = tracks[d]
        base = source["views"][d]["pose"]["rotations"]
        if not isinstance(track, list) or not 2 <= len(track) <= end+1:
            raise ValueError("invalid keyframe count")
        previous = -1
        for key in track:
            if (not isinstance(key, dict) or set(key) != {"frame", "rotations"}
                or type(key["frame"]) is not int or not previous < key["frame"] <= end):
                raise ValueError("invalid keyframe order")
            rotations(base, key["rotations"])
            previous = key["frame"]
        if track[0]["frame"] != 0 or previous != end:
            raise ValueError("missing endpoint")
        if job["loop"] and rotations(base, track[0]["rotations"]) != rotations(base, track[-1]["rotations"]):
            raise ValueError("loop must close")
    frames = []
    for i in range(n):
        frame = deepcopy(source)
        for d in DIRECTIONS:
            pose = frame["views"][d]["pose"]
            pose["rotations"] = sample(tracks[d], i, pose["rotations"])
        frames.append(frame)
    return frames

def render_pose(view):
    """Rebuild geometric parts from native FK, then validate contacts and outfit."""
    rig, style = view["rig"], view["appearance"]
    frames = forward_kinematics(rig, view["pose"]["rotations"])
    if (set(style) != {"schema", "light", "parts"}
        or style["schema"] != "A7_ANATOMY_APPEARANCE_V1"
        or set(style["parts"]) != set(anatomy.PARENTS)):
        raise ValueError("invalid appearance")
    size = rig["condition"]["canvas"]
    body = {"schema": anatomy.SCHEMA, "family": rig["condition"]["category"],
            "size": size, "view": "front", "light": deepcopy(style["light"]),
            "parts": [], "joints": []}
    masks = {}
    for role, parent in anatomy.PARENTS.items():
        f = frames[role]
        p = deepcopy(style["parts"][role])
        if not set(p) <= STYLE_FIELDS or not {"formula", "color", "ambient", "specular"} <= set(p):
            raise ValueError("appearance may not override geometry")
        p.update(size=size, light=deepcopy(body["light"]), center=f["center"],
                 rx=f["radii"][0], ry=f["radii"][1], depth=f["depth"], angle=f["angle"])
        anchor = f["pivot"] if parent else None
        body["parts"].append({"id": role, "parent": parent, "anchor": anchor, "primitive": p})
        masks[role] = fields(p)[1]
        if parent:
            body["joints"].append({"parent": parent, "child": role,
                "pixel": anatomy._contact(anchor, masks[parent], masks[role])})
    # The existing outfit renderer verifies the posed body and its equipment.
    rgba, _, _, _, _ = render_sample(body, extract_rig(body), appearance(body), view["outfit"])
    return Image.fromarray(rgba), frames

def _same(a, b):
    return a.size == b.size and a.tobytes() == b.tobytes()

def _distinct_views(images):
    for i, d in enumerate(DIRECTIONS):
        a = images[d].crop(images[d].getchannel("A").getbbox())
        for e in DIRECTIONS[i+1:]:
            b = images[e].crop(images[e].getchannel("A").getbbox())
            if _same(a,b) or _same(ImageOps.mirror(a),b):
                raise ValueError("duplicate or mirrored direction")

def run(job, expected, renderer=render_pose):
    planned = prepare(job, expected)
    size = job["viewsJob"]["canvas"]
    n = len(planned)
    images, poses, rows = {}, {}, []
    for i, frame in enumerate(planned):
        cells, joints, errors = {}, {}, {}
        for d in DIRECTIONS:
            try:
                image, pose = renderer(frame["views"][d])
                if image.mode != "RGBA" or image.size != (size,size):
                    raise ValueError("invalid raster")
                bounds = image.getchannel("A").getbbox()
                if not bounds or bounds[0] == 0 or bounds[1] == 0 or bounds[2] == size or bounds[3] == size:
                    raise ValueError("empty or clipped frame")
                cells[d], joints[d] = image, pose
            except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
                errors[d] = str(exc)
        if not errors:
            try:
                _distinct_views(cells)
                images[i], poses[i] = cells, joints
            except ValueError as exc:
                errors["views"] = str(exc)
        rows.append({"index": i, "timeMs": i*job["frameDurationMs"],
                     "status": "blocked" if errors else "review_required", "errors": errors})
    pairs = [(i,i+1) for i in range(n-1)]
    if job["loop"]:
        pairs.append((n-1,0))
    transitions = []
    for d in DIRECTIONS:
        for i,j in pairs:
            step = None
            if i in poses and j in poses:
                step = max(math.dist(poses[i][d][k]["pivot"],poses[j][d][k]["pivot"])*size/2
                           for k in anatomy.PARENTS)
            transitions.append({"direction": d, "from": i, "to": j, "maxJointStepPx": step,
                                "passed": step is not None and step <= job["maxJointStepPx"]})
    distinct = {d: len({cells[d].tobytes() for cells in images.values()}) for d in DIRECTIONS}
    complete = len(images)==n and all(t["passed"] for t in transitions) and min(distinct.values())>=2
    report = {"contract": RESULT, "jobSha256": expected, "clipId": job["clipId"],
              "status": "review_required" if complete else "blocked", "frameCount": n,
              "validFrames": len(images), "frameDurationMs": job["frameDurationMs"],
              "durationMs": n*job["frameDurationMs"], "loop": job["loop"],
              "directionOrder": list(DIRECTIONS), "anchor": job["viewsJob"]["anchor"],
              "frames": rows, "transitions": transitions, "distinctFrames": distinct,
              "footContactSolved": False, "artApproved": False, "runtimePromotion": False,
              "trainingEligible": False, "sheetLayout": None}
    sheet = None
    if complete:
        sheet = Image.new("RGBA",(size*n,size*4))
        layout = []
        for row,d in enumerate(DIRECTIONS):
            for i in range(n):
                sheet.paste(images[i][d],(i*size,row*size))
                layout.append({"direction":d,"index":i,"frame":[i*size,row*size,size,size],
                               "anchor":report["anchor"],"durationMs":job["frameDurationMs"]})
        report["sheetLayout"] = layout
    return report, sheet

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--job-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    job = json.loads(args.job.read_text(encoding="utf-8"))
    report, sheet = run(job, args.job_sha)
    args.output.mkdir(parents=True, exist_ok=False)
    if sheet is not None:
        sheet.save(args.output/"spritesheet.png")
    (args.output/"animation.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return 0 if sheet is not None else 3

if __name__ == "__main__":
    raise SystemExit(main())
