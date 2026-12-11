"""Reusable, strictly validated joint-keyframe animation, independent of the renderer."""
from dataclasses import dataclass, replace
import math

from .volume_validation import fields, array, number, obj, vector, fail
from .volume_foot_contact import validate_contacts, center_xy, contact_offset
from .volume_air_phase import validate_air_phases, air_height
from .volume_foot_ik import air_contact_ranges, prepare_foot_ik
from .volume_geometry import subtract
from .volume_ik_clip import sample_target, validate_ik_controls
from .volume_ik_rig import IKTarget, add, euler_rotation

CONTRACT = "A7_VOLUME_CLIP_V1"
ZERO = (0, 0, 0)


def validate_clip(clip, rig):
    data = fields(clip, "clip", {"contract", "id", "loop", "frameCount",
                  "frameDurationMs", "groundParts", "keyframes"},
                  {"footContacts", "airPhases", "groundMode", "ikTargets", "footIK",
                   "equipmentContacts"})
    if data["contract"] != CONTRACT:
        fail("clip.contract", "Unsupported animation contract")
    name = data["id"]
    if not isinstance(name, str) or not name.isascii() or not name.isidentifier():
        fail("clip.id", "Expected ASCII identifier")
    if type(data["loop"]) is not bool:
        fail("clip.loop", "Expected boolean")
    number(data["frameCount"], "clip.frameCount", 4, 32, integer=True)
    number(data["frameDurationMs"], "clip.frameDurationMs", 20, 1000, integer=True)
    if data["frameDurationMs"] % 10:
        fail("clip.frameDurationMs", "Expected multiples of 10 for GIF timing")
    ground = array(data["groundParts"], "clip.groundParts", 1, 256)
    if any(not isinstance(p, str) or p not in rig.bindings for p in ground):
        fail("clip.groundParts", "Unknown mesh part")
    if len(set(ground)) != len(ground):
        fail("clip.groundParts", "Duplicate mesh part")
    if data.get("groundMode", "parts") not in ("parts", "mesh"):
        fail("clip.groundMode", "Expected parts or mesh")
    if "footContacts" in data:
        validate_contacts(data["footContacts"], ground, rig)
    validate_ik_controls(data, rig, ground)
    if "airPhases" in data:
        contacts = (air_contact_ranges(data["footIK"]) if "footIK" in data
                    else data.get("footContacts", []))
        validate_air_phases(data["airPhases"], contacts,
                            data["frameCount"], data["loop"])
    keys = array(data["keyframes"], "clip.keyframes", 2, 32)
    previous = -1
    for i, key in enumerate(keys):
        path = f"clip.keyframes[{i}]"
        fields(key, path, {"time", "rotations"}, set())
        number(key["time"], path+".time", 0, 1)
        if key["time"] <= previous:
            fail(path+".time", "Keyframes must increase")
        previous = key["time"]
        rotations = obj(key["rotations"], path+".rotations")
        for joint, angles in rotations.items():
            if joint not in rig.joints:
                fail(path+".rotations", "Unknown joint")
            vector(angles, path+".rotations."+joint, -180, 180)
    if keys[0]["time"] != 0 or keys[-1]["time"] != 1:
        fail("clip.keyframes", "Endpoints must be 0 and 1")
    if data["loop"] and any(tuple(keys[0]["rotations"].get(j, ZERO)) !=
                            tuple(keys[-1]["rotations"].get(j, ZERO)) for j in rig.joints):
        fail("clip.keyframes", "Loop endpoints must match")
    return data


def sample_pose(keys, time):
    """Sample validated keys; omitted joints mean bind pose, not previous value."""
    for a, b in zip(keys, keys[1:]):
        if time <= b["time"]:
            t = (time-a["time"])/(b["time"]-a["time"])
            t = t*t*(3-2*t)
            # Exact endpoint values avoid cancellation on return to bind pose.
            joints = a["rotations"].keys() | b["rotations"].keys()
            if time == a["time"]:
                return {j: tuple(a["rotations"].get(j, ZERO)) for j in joints}
            if time == b["time"]:
                return {j: tuple(b["rotations"].get(j, ZERO)) for j in joints}
            return {j: tuple(x+(y-x)*t for x,y in zip(a["rotations"].get(j, ZERO),
                        b["rotations"].get(j, ZERO))) for j in joints}
    raise ValueError("Time outside timeline")


@dataclass(frozen=True)
class ClipSample:
    time: float
    triangles: list
    joints: dict
    foot_contacts: dict
    foot_anchors: dict
    foot_residuals: dict
    equipment_contacts: dict
    foot_loads: dict


def clip_frames(triangles, rig, clip):
    """Return the normal exported timeline as poses of the input mesh."""
    yield from _clip_poses(triangles, rig, clip, observe=False, include_endpoint=False)


def clip_samples(triangles, rig, clip, *, include_endpoint=False):
    """Observe poses, joints, and contacts through the same path used to render clips."""
    yield from _clip_poses(triangles, rig, clip, observe=True, include_endpoint=include_endpoint)


def _clip_poses(triangles, rig, clip, *, observe, include_endpoint):
    clip = validate_clip(clip, rig)
    count = clip["frameCount"]
    denominator = count if clip["loop"] else count-1
    support = set(rig.bindings) if clip.get("groundMode") == "mesh" else set(clip["groundParts"])
    triangles = list(triangles)
    contacts = clip.get("footContacts", [])
    keys = clip["keyframes"]
    anchors = [center_xy(rig.pose(triangles, sample_pose(keys, c["anchor"])), c["part"])
               for c in contacts]
    tracks = clip.get("ikTargets", {})
    grips = {name: (rig.equipment_contacts[name], weight)
             for name, weight in clip.get("equipmentContacts", {}).items() if weight}
    grip_drivers = {item.chain: (item, weight) for item, weight in grips.values()
                    if item.chain is not None}
    plan = None
    if "footIK" in clip:
        chains = {name: chain.joints for name, chain in rig.ik_chains.items()}
        foot_chains = {item["chain"] for item in clip["footIK"]["contacts"]}
        reach = {name: rig.ik_chains[name].reach(rig) for name in foot_chains}
        plan = prepare_foot_ik(clip["footIK"], triangles, rig, chains,
                               lambda time: rig.pose_state(sample_pose(keys, time)).positions(),
                               ground=clip["groundParts"])
    for index in range(count + int(include_endpoint and clip["loop"])):
        time = index/denominator
        state = rig.pose_state(sample_pose(keys, time))
        lift = air_height(time, clip.get("airPhases", []))
        targets = {name: sample_target(track, time) for name, track in tracks.items()}
        feet = {}
        if plan is not None:
            ground = support_height(triangles, support, state, rig)
            foot_frame = plan.sample(time, state.positions(), (0, 0, -ground+lift), reach)
            translation, feet = foot_frame.translation, foot_frame.targets
            targets.update({name: IKTarget(subtract(foot.position, translation), foot.blend,
                                            orientation=euler_rotation(foot.orientation))
                            for name, foot in feet.items()})
        for name in rig.ik_order:
            if name in grip_drivers:
                item, weight = grip_drivers[name]
                state.solve(name, replace(state.equipment_target(item), blend=weight))
            elif name in targets:
                state.solve(name, targets[name])
            if plan is not None and name in foot_chains:
                clearance = plan.clearance_lift(name, foot_frame, state.point)
                if clearance > 1e-9:
                    joints = rig.ik_chains[name].joints
                    ankle = joints[-1]
                    pole = state.pivot(joints[1]) if len(joints) == 3 else None
                    state.solve(name, IKTarget(add(state.pivot(ankle), (0, 0, clearance)),
                                                pole=pole, orientation=state.orientation(ankle)))
        if plan is not None:
            posed = rig.pose(triangles, translation=translation, state=state)
        else:
            raw = rig.pose(triangles, state=state)
            ground = min(p[2] for name, _, vertices in raw if name in support for p in vertices)
            dx, dy = contact_offset(raw, time, contacts, anchors)
            translation = (dx, dy, -ground+lift)
            if lift:
                posed = [(name, mat, tuple((x+dx, y+dy, z-ground+lift) for x, y, z in vertices))
                         for name, mat, vertices in raw]
            elif dx or dy:
                posed = [(name, mat, tuple((x+dx, y+dy, z-ground) for x, y, z in vertices))
                         for name, mat, vertices in raw]
            else:
                posed = [(name, mat, tuple((x, y, z-ground) for x, y, z in vertices))
                         for name, mat, vertices in raw]
        if not observe:
            yield posed
            continue
        joints = {name: add(point, translation) for name, point in state.positions().items()}
        foot_weights = {foot.part: foot.blend for foot in feet.values()}
        foot_anchors = {foot.part: foot.position for foot in feet.values()}
        foot_residuals = {foot.part: math.dist(joints[rig.ik_chains[name].joints[-1]],
                                             foot.position) for name, foot in feet.items()}
        foot_loads = {foot.part: foot.load_fraction for foot in feet.values()}
        for contact in contacts:
            start, end, blend = (contact[key] for key in ("start", "end", "blend"))
            if start < time < end:
                weight = min(1.0, (time-start)/blend, (end-time)/blend)
                foot_weights[contact["part"]] = weight*weight*(3-2*weight)
                foot_loads[contact["part"]] = 1.0
        errors = {name: state.equipment_error(item) for name, (item, _) in grips.items()}
        yield ClipSample(time, posed, joints, foot_weights, foot_anchors, foot_residuals,
                         errors, foot_loads)


def support_height(triangles, support, state, rig):
    if support & rig.skin_chains.keys():
        posed = rig.pose(triangles, state=state)
        return min(p[2] for name, _, vertices in posed if name in support for p in vertices)
    points = {(name, p) for name, _, vertices in triangles if name in support for p in vertices}
    return min(state.point(rig.bindings[name], p)[2] for name, p in points)
