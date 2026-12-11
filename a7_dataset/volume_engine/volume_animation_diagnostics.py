"""Measure animation geometry and contact integrity in world space."""
from dataclasses import dataclass, field
import math

from .volume_ik import flexion_degrees


@dataclass(frozen=True)
class ContactMeasurement:
    position: tuple
    target: tuple
    weight: float = 1.0


@dataclass(frozen=True)
class AnimationSample:
    time: float
    triangles: list
    joints: dict = field(default_factory=dict)
    feet: dict = field(default_factory=dict)
    equipment: dict = field(default_factory=dict)
    foot_residuals: dict = field(default_factory=dict)


@dataclass(frozen=True)
class JointBend:
    parent: str
    joint: str
    child: str
    minimum: float
    maximum: float


@dataclass(frozen=True)
class Tolerances:
    foot_slip: float = .02
    penetration: float = .005
    limb_length: float = 1e-6
    vertex_step: float = .5
    joint_angle: float = .1
    equipment_gap: float = .02
    velocity_change: float = .5
    loop_endpoint: float = 1e-6


def _full_contacts(contacts):
    return {name: measurement for name, measurement in contacts.items()
            if measurement.weight >= 1.0 - 1e-9}


def _bend_error(joints, limit):
    start, pivot, end = (joints[name] for name in (limit.parent, limit.joint, limit.child))
    try:
        angle = flexion_degrees(start, pivot, end)
    except ValueError:
        return None
    return max(0., limit.minimum - angle, angle - limit.maximum)


def _mesh_parts(triangles):
    parts = {}
    for part, material, vertices in triangles:
        parts.setdefault(part, []).append((material, vertices))
    return parts


def _part_step(first, second):
    if len(first) != len(second):
        return None
    greatest = 0.
    for (material, points), (other_material, other_points) in zip(first, second, strict=True):
        if material != other_material or len(points) != len(other_points):
            return None
        greatest = max(greatest, max((math.dist(a, b) for a, b in
                                     zip(points, other_points, strict=True)), default=0.))
    return greatest


def diagnose_animation(samples, *, rest_joints=None, segments=(), bends=(), loop=False,
                       endpoint=None, ground_z=0., ground_parts=None, tolerances=Tolerances()):
    """Evaluate clip samples with optional rest joints and unsampled phase-one pose.

    A cyclic clip covers [0, 1) and the last sample is compared with the first
    across its actual remaining time. If supplied, the phase-one endpoint is
    compared directly with phase zero to measure a true loop closure residual.
    Distance metrics are in mesh units. Velocity changes use mesh units per
    nominal sampled frame, and joint bend deviations are in degrees.
    """
    samples = tuple(samples)
    times = [sample.time for sample in samples]
    if not times or not all(math.isfinite(time) and 0 <= time <= 1 for time in times):
        raise ValueError("Expected samples with finite phases in [0, 1]")
    if any(after <= before for before, after in zip(times, times[1:])):
        raise ValueError("Sample phases must increase")
    if loop and (times[0] != 0 or times[-1] >= 1):
        raise ValueError("Loop samples must start at zero and exclude phase one")
    if endpoint is not None and (not loop or endpoint.time != 1):
        raise ValueError("Expected a phase-one endpoint for a cyclic clip")

    rest_joints = rest_joints or {}
    rest_lengths = {(parent, child): math.dist(rest_joints[parent], rest_joints[child])
                    for parent, child in sorted(set(segments))}
    bends = tuple(bends)
    if ground_parts is not None:
        ground_parts = set(ground_parts)
    meshes = [_mesh_parts(sample.triangles) for sample in samples]
    contacts = [_full_contacts(sample.feet) for sample in samples]
    metrics = dict.fromkeys(("footSlip", "footAnchorError", "footTargetError", "groundPenetration", "limbLengthError",
                             "vertexStep", "jointLimitError", "equipmentGap", "velocityChange",
                             "loopStep"), 0.)
    metrics["loopEndpointError"] = 0. if endpoint is not None else None
    findings = []

    def record(metric, value, threshold, index, subject, *, seam=False):
        metrics[metric] = max(metrics[metric], value)
        if value > threshold:
            findings.append({"kind": metric, "sample": index, "subject": subject,
                             "value": value, "threshold": threshold, "seam": seam})

    for index, (frame, parts) in enumerate(zip(samples, meshes, strict=True)):
        for part in sorted(parts):
            if ground_parts is not None and part not in ground_parts:
                continue
            lowest = min(point[2] for _, vertices in parts[part] for point in vertices)
            record("groundPenetration", max(0., ground_z - lowest),
                   tolerances.penetration, index, part)
        for name, measurement in sorted(contacts[index].items()):
            record("footAnchorError", math.dist(measurement.position, measurement.target),
                   tolerances.foot_slip, index, name)
        for name, value in sorted(frame.foot_residuals.items()):
            if name in contacts[index]:
                record("footTargetError", value, tolerances.foot_slip, index, name)
        for name, value in sorted(frame.equipment.items()):
            record("equipmentGap", value, tolerances.equipment_gap, index, name)
        for (parent, child), length in rest_lengths.items():
            measured = math.dist(frame.joints[parent], frame.joints[child])
            record("limbLengthError", abs(length - measured), tolerances.limb_length,
                   index, child)
        for bend in bends:
            error = _bend_error(frame.joints, bend)
            if error is None:
                findings.append({"kind": "degenerateJoint", "sample": index,
                                 "subject": bend.joint, "seam": False})
            else:
                record("jointLimitError", error, tolerances.joint_angle, index, bend.joint)

    previous_velocities = {}
    first_velocities = {}
    edges = [(index - 1, index, times[index] - times[index - 1], False)
             for index in range(1, len(samples))]
    if loop and len(samples) > 1:
        edges.append((len(samples) - 1, 0, 1 - times[-1], True))
    nominal_step = 1 / (len(samples) if loop else max(1, len(samples) - 1))

    def compare_mesh(before, after, index, seam, endpoint_check=False):
        for part in sorted(before.keys() | after.keys()):
            movement = _part_step(before.get(part, ()), after.get(part, ()))
            if movement is None:
                findings.append({"kind": "meshIdentity", "sample": index,
                                 "subject": part, "seam": seam})
            elif endpoint_check:
                record("loopEndpointError", movement, tolerances.loop_endpoint, index, part,
                       seam=True)
            else:
                metric = "loopStep" if seam else "vertexStep"
                record(metric, movement, tolerances.vertex_step, index, part, seam=seam)

    for previous, index, duration, seam in edges:
        compare_mesh(meshes[previous], meshes[index], index, seam)
        supports_before, supports_after = contacts[previous], contacts[index]
        for name in sorted(supports_before.keys() & supports_after.keys()):
            record("footSlip", math.dist(supports_before[name].position,
                                        supports_after[name].position),
                   tolerances.foot_slip, index, name, seam=seam)
        before, after = samples[previous].joints, samples[index].joints
        velocities = {joint: tuple((b - a) * nominal_step / duration
                                   for a, b in zip(before[joint], after[joint], strict=True))
                      for joint in sorted(before.keys() & after.keys())}
        if previous == 0:
            first_velocities = velocities
        for joint in sorted(previous_velocities.keys() & velocities.keys()):
            record("velocityChange", math.dist(previous_velocities[joint], velocities[joint]),
                   tolerances.velocity_change, previous, joint, seam=seam)
        if seam:
            for joint in sorted(velocities.keys() & first_velocities.keys()):
                record("velocityChange", math.dist(velocities[joint], first_velocities[joint]),
                       tolerances.velocity_change, 0, joint, seam=True)
        previous_velocities = velocities

    if endpoint is not None:
        compare_mesh(meshes[0], _mesh_parts(endpoint.triangles), 0, True, endpoint_check=True)
        joints = samples[0].joints
        for name in sorted(joints.keys() & endpoint.joints.keys()):
            record("loopEndpointError", math.dist(joints[name], endpoint.joints[name]),
                   tolerances.loop_endpoint, 0, name, seam=True)

    return {"units": {"distance": "mesh", "velocityChange": "meshPerFrame", "angle": "degrees"},
            "sampleCount": len(samples), "fullSupportSamples": sum(map(len, contacts)),
            "metrics": metrics, "findings": findings}
