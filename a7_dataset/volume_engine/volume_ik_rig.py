"""Rigid reconstruction of a solved IK pose in the rig's bind coordinate frame."""
from dataclasses import dataclass
import math

from .volume_geometry import cross, rotate_xyz, subtract
from .volume_ik import solve_chain, two_link_reach

IDENTITY = (1.0, 0.0, 0.0, 0.0)
ZERO = (0.0, 0.0, 0.0)
AXES = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


@dataclass(frozen=True)
class IKChain:
    joints: tuple
    limits: tuple
    pole: tuple | None = None

    def reach(self, rig):
        lengths = [math.dist(rig.joints[a].pivot, rig.joints[b].pivot)
                   for a, b in zip(self.joints, self.joints[1:])]
        if len(lengths) == 2:
            return two_link_reach(lengths, self.limits[0])
        total = sum(lengths)
        return max(0.0, 2 * max(lengths) - total), total


@dataclass(frozen=True)
class IKTarget:
    position: tuple
    blend: float = 1.0
    pole: tuple | None = None
    orientation: tuple | None = None  # quaternion in model axes


@dataclass(frozen=True)
class EquipmentContact:
    part: str
    socket: tuple
    joint: str
    effector: tuple
    chain: str | None = None
    orientation: tuple = ZERO


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def multiply(a, b):
    aw, *av = a
    bw, *bv = b
    return (aw * bw - dot(av, bv),
            *(aw * y + bw * x + z for x, y, z in zip(av, bv, cross(av, bv))))


def rotate(q, v):
    if q == IDENTITY:
        return v
    w, *axis = q
    t = tuple(2 * x for x in cross(axis, v))
    return tuple(x + w * y + z for x, y, z in zip(v, t, cross(axis, t)))


def unit(v):
    length = math.hypot(*v)
    return tuple(x / length for x in v)


def euler_rotation(angles):
    q = IDENTITY
    for angle, axis in zip(angles, AXES):
        half = math.radians(angle) / 2
        q = multiply((math.cos(half), *(x * math.sin(half) for x in axis)), q)
    return q


def rotation_between(a, b):
    a, b = unit(a), unit(b)
    cosine = dot(a, b)
    axis = cross(a, b)
    sine = math.hypot(*axis)
    if sine < 1e-15:
        if cosine > 0:
            return IDENTITY
        fallback = min(AXES, key=lambda basis: abs(dot(basis, a)))
        return (0.0, *unit(cross(a, fallback)))
    half = math.atan2(sine, cosine) / 2
    return (math.cos(half), *(x * math.sin(half) / sine for x in axis))


def interpolate_rotation(a, b, weight):
    if weight == 0:
        return a
    if weight == 1:
        return b
    cosine = dot(a, b)
    if cosine < 0:
        b, cosine = tuple(-x for x in b), -cosine
    if cosine > 0.9995:
        return unit(tuple(x + (y - x) * weight for x, y in zip(a, b)))
    angle = math.acos(cosine)
    denominator = math.sin(angle)
    return tuple((x * math.sin((1 - weight) * angle) + y * math.sin(weight * angle))
                 / denominator for x, y in zip(a, b))


class PoseState:
    """FK transforms with optional world-space rigid overrides for solved joints."""

    def __init__(self, rig, rotations):
        self.rig = rig
        self.rotations = rotations
        self.overrides = {}
        self._local = {}

    def point(self, joint, point):
        for name in self.rig.chains[joint]:
            if name in self.overrides:
                rotation, position = self.overrides[name]
                return add(position, rotate(rotation, subtract(point, self.rig.joints[name].pivot)))
            if name in self.rotations:
                pivot = self.rig.joints[name].pivot
                point = add(rotate_xyz(subtract(point, pivot), self.rotations[name]), pivot)
        return point

    def orientation(self, joint):
        rotation = IDENTITY
        for name in self.rig.chains[joint]:
            if name in self.overrides:
                return multiply(self.overrides[name][0], rotation)
            if name in self.rotations:
                if name not in self._local:
                    self._local[name] = euler_rotation(self.rotations[name])
                rotation = multiply(self._local[name], rotation)
        return rotation

    def pivot(self, joint):
        return self.point(joint, self.rig.joints[joint].pivot)

    def positions(self):
        return {joint: self.pivot(joint) for joint in self.rig.joints}

    def solve(self, chain_name, target):
        chain = self.rig.ik_chains[chain_name]
        if not target.blend:
            return
        names = chain.joints
        points = tuple(self.pivot(name) for name in names)
        orientations = tuple(self.orientation(name) for name in names)
        pole = target.pole
        if pole is None and chain.pole is not None:
            parent = self.rig.joints[names[0]].parent
            pole = self.point(parent, chain.pole) if parent is not None else chain.pole
        result = solve_chain(points, target.position, pole=pole, limits=chain.limits,
                             blend=target.blend)
        for index, name in enumerate(names[:-1]):
            previous = subtract(points[index + 1], points[index])
            solved = subtract(result.points[index + 1], result.points[index])
            correction = rotation_between(previous, solved)
            self.overrides[name] = (multiply(correction, orientations[index]), result.points[index])
        if target.orientation is None:
            rotation = multiply(correction, orientations[-1])
        else:
            rotation = interpolate_rotation(orientations[-1], target.orientation, target.blend)
        self.overrides[names[-1]] = (rotation, result.points[-1])

    def equipment_target(self, contact):
        owner = self.rig.bindings[contact.part]
        orientation = multiply(self.orientation(owner), euler_rotation(contact.orientation))
        socket = self.point(owner, contact.socket)
        offset = subtract(contact.effector, self.rig.joints[contact.joint].pivot)
        return IKTarget(subtract(socket, rotate(orientation, offset)), orientation=orientation)

    def equipment_error(self, contact):
        socket = self.point(self.rig.bindings[contact.part], contact.socket)
        return math.dist(socket, self.point(contact.joint, contact.effector))
