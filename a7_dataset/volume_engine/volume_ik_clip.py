"""Validation and sampling for opt-in spatial targets and grip constraints."""
from .volume_foot_ik import validate_foot_ik
from .volume_ik_rig import IKTarget, euler_rotation, interpolate_rotation
from .volume_validation import array, fail, fields, number, obj, vector


def validate_ik_controls(clip, rig, ground):
    occupied = set()
    tracks = obj(clip.get("ikTargets", {}), "clip.ikTargets")
    for chain, keys in tracks.items():
        path = f"clip.ikTargets.{chain}"
        if chain not in rig.ik_chains:
            fail(path, "Unknown IK chain")
        validate_track(keys, path, clip["loop"])
        occupied.add(chain)
    if "footIK" in clip:
        if "footContacts" in clip:
            fail("clip.footIK", "Choose one foot contact mode")
        chain_joints = {name: chain.joints for name, chain in rig.ik_chains.items()}
        validate_foot_ik(clip["footIK"], ground, rig, chain_joints, loop=clip["loop"])
        feet = {item["chain"] for item in clip["footIK"]["contacts"]}
        if feet & occupied:
            fail("clip.footIK", "A chain may have only one IK driver")
        occupied.update(feet)
    for name, weight in obj(clip.get("equipmentContacts", {}), "clip.equipmentContacts").items():
        path = f"clip.equipmentContacts.{name}"
        if name not in rig.equipment_contacts:
            fail(path, "Unknown equipment contact")
        number(weight, path, 0, 1)
        chain = rig.equipment_contacts[name].chain
        if weight and chain is not None:
            if chain in occupied:
                fail(path, "A chain may have only one IK driver")
            occupied.add(chain)


def validate_track(keys, path, loop):
    array(keys, path, 2, 32)
    previous = -1
    for index, key in enumerate(keys):
        location = f"{path}[{index}]"
        fields(key, location, {"time", "position"}, {"blend", "pole", "orientation"})
        number(key["time"], location + ".time", 0, 1)
        if key["time"] <= previous:
            fail(location + ".time", "Keyframes must increase")
        previous = key["time"]
        vector(key["position"], location + ".position", -40, 40)
        if "blend" in key:
            number(key["blend"], location + ".blend", 0, 1)
        for item, limit in (("pole", 40), ("orientation", 180)):
            if (item in key) != (item in keys[0]):
                fail(location + "." + item, "Provide on every keyframe when used")
            if item in key:
                vector(key[item], location + "." + item, -limit, limit)
    if keys[0]["time"] != 0 or keys[-1]["time"] != 1:
        fail(path, "Endpoints must be 0 and 1")
    if loop and any(keys[0].get(item, default) != keys[-1].get(item, default)
                    for item, default in (("position", None), ("blend", 1),
                                          ("pole", None), ("orientation", None))):
        fail(path, "Loop endpoints must match")


def sample_target(keys, time):
    for a, b in zip(keys, keys[1:]):
        if time <= b["time"]:
            fraction = (time - a["time"]) / (b["time"] - a["time"])
            fraction = fraction * fraction * (3 - 2 * fraction)
            position = interpolate_vector(a["position"], b["position"], fraction)
            blend = interpolate_vector((a.get("blend", 1),), (b.get("blend", 1),), fraction)[0]
            pole = interpolate_vector(a["pole"], b["pole"], fraction) if "pole" in a else None
            orientation = None
            if "orientation" in a:
                orientation = interpolate_rotation(euler_rotation(a["orientation"]),
                                                   euler_rotation(b["orientation"]), fraction)
            return IKTarget(position, blend, pole, orientation)
    raise ValueError("Time outside IK timeline")


def interpolate_vector(a, b, weight):
    if weight == 0:
        return tuple(a)
    if weight == 1:
        return tuple(b)
    return tuple(x + (y - x) * weight for x, y in zip(a, b))
