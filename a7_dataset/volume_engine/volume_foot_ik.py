"""Model-space foot plants for opt-in IK clips.

A plant anchors the terminal joint's horizontal position at an authored
sample. Its vertical position places the lowest configured rigid foot vertex on
the ground plane for the requested orientation. Each leg has its own contact
timeline. The pose solver receives ankle targets and one pelvis translation.
"""
from dataclasses import dataclass
import math

from .volume_geometry import rotate_xyz, subtract
from .volume_validation import array, fail, fields, number, vector

Vec3 = tuple[float, float, float]
_ZERO = (0.0, 0.0, 0.0)
_PATH = "clip.footIK"


def _ranges(start, end):
    if start < end:
        return ((start, end),)
    return ((0, end), (start, 1)) if end else ((start, 1),)


def _elapsed(time, start, end):
    elapsed = time - start
    return elapsed + 1 if start > end and elapsed < 0 else elapsed


def air_contact_ranges(spec):
    """Expand wrapped stance into intervals understood by the air-phase validator."""
    return [{"start": start, "end": end}
            for contact in spec["contacts"]
            for start, end in _ranges(contact["start"], contact["end"])]


def validate_foot_ik(spec, ground, rig, chain_joints, *, loop):
    data = fields(spec, _PATH, {"contacts"},
                  {"maxPelvisHeight", "maxPelvisShift", "cycleTravel"})
    for key in ("maxPelvisHeight", "maxPelvisShift"):
        if key in data:
            number(data[key], _PATH + "." + key, 0, 20)
    travel = data.get("cycleTravel", list(_ZERO))
    vector(travel, _PATH + ".cycleTravel", -40, 40)
    if travel[2] != 0:
        fail(_PATH + ".cycleTravel", "Cycle travel must be horizontal")
    if any(travel) and not loop:
        fail(_PATH + ".cycleTravel", "Cycle travel requires a loop")
    schedules = {}
    part_chains = {}
    chain_parts = {}
    used_joints = set()
    roots = []
    for index, item in enumerate(array(data["contacts"], _PATH + ".contacts", 1, 32)):
        path = f"{_PATH}.contacts[{index}]"
        contact = fields(item, path, {"chain", "part", "start", "end", "anchor", "blend"},
                         {"orientation", "load"})
        chain, part = contact["chain"], contact["part"]
        if not isinstance(chain, str) or chain not in chain_joints:
            fail(path + ".chain", "Unknown IK chain")
        if not isinstance(part, str) or part not in ground:
            fail(path + ".part", "Contact part must be in groundParts")
        if part in rig.skin_chains or rig.bindings[part] != chain_joints[chain][-1]:
            fail(path + ".part", "Contact part must bind rigidly to the terminal joint")
        if (part_chains.setdefault(part, chain) != chain
                or chain_parts.setdefault(chain, part) != part):
            fail(path + ".part", "A foot part and its chain must pair consistently")
        if chain not in schedules:
            chain_root = chain_joints[chain][0]
            joints = set(chain_joints[chain])
            if (joints & used_joints or used_joints.intersection(rig.chains[chain_root])
                    or any(joints.intersection(rig.chains[root]) for root in roots)):
                fail(path + ".chain", "Foot chains must use independent branches")
            used_joints.update(joints)
            roots.append(chain_root)
            schedules[chain] = []
        for key in ("start", "end", "anchor", "blend"):
            number(contact[key], path + "." + key, 0, 1)
        start, end, anchor, blend = (contact[key] for key in ("start", "end", "anchor", "blend"))
        if start == 1 or start == end or (start > end and not loop):
            fail(path, "Contact must be nonempty and only loops can wrap")
        duration = _elapsed(end, start, end)
        if blend == 0:
            if start != 0 or end != 1 or not loop or any(travel):
                fail(path + ".blend", "A zero blend requires a stationary full-cycle contact")
        elif blend >= duration / 2:
            fail(path + ".blend", "Blend must be shorter than half the contact")
        anchor_elapsed = _elapsed(anchor, start, end)
        if not blend - 1e-12 <= anchor_elapsed <= duration - blend + 1e-12:
            fail(path + ".anchor", "Anchor must be in the full-contact interval")
        for lo, hi in _ranges(start, end):
            if any(lo < old_hi and old_lo < hi for old_lo, old_hi in schedules[chain]):
                fail(path, "Contacts for the same foot must not overlap")
            schedules[chain].append((lo, hi))
        if "orientation" in contact:
            vector(contact["orientation"], path + ".orientation", -180, 180)
        if "load" in contact:
            number(contact["load"], path + ".load", 0, 1, exclusive_low=True)
    return data


@dataclass(frozen=True)
class FootTarget:
    part: str
    position: Vec3
    orientation: Vec3
    blend: float
    load_fraction: float


@dataclass(frozen=True)
class FootFrame:
    translation: Vec3
    targets: dict[str, FootTarget]


@dataclass(frozen=True)
class _Plant:
    chain: str
    part: str
    root: str
    start: float
    end: float
    anchor: float
    blend: float
    load: float
    pivot: Vec3
    orientation: Vec3

    def strength(self, time):
        if self.blend == 0:
            return 1.0
        elapsed = _elapsed(time, self.start, self.end)
        remaining = _elapsed(self.end, self.start, self.end) - elapsed
        t = max(0.0, min(1.0, elapsed / self.blend, remaining / self.blend))
        return t * t * (3 - 2 * t)

    def position(self, time, travel):
        delta = _elapsed(self.anchor, self.start, self.end) - _elapsed(time, self.start, self.end)
        return tuple(value + distance * delta for value, distance in zip(self.pivot, travel))


@dataclass(frozen=True)
class _FootPlan:
    plants: tuple[_Plant, ...]
    roots: tuple[str, ...]
    pelvis_height: float
    pelvis_shift: float
    travel: Vec3
    ground_geometry: dict[str, tuple[str, tuple[Vec3, ...]]]

    def clearance_lift(self, chain, frame, transform):
        """Return the correction for a swinging or releasing foot below the plane."""
        target = frame.targets.get(chain)
        if not frame.targets or chain not in self.ground_geometry or (target and target.blend == 1):
            return 0.0
        ankle, vertices = self.ground_geometry[chain]
        bottom = min(transform(ankle, point)[2] for point in vertices) + frame.translation[2]
        return -bottom if bottom < -1e-9 else 0.0

    def sample(self, time, joint_positions, base_translation, chain_reach):
        """Resolve stance targets in the same translated frame as the output mesh."""
        active = []
        for plant in self.plants:
            strength = plant.strength(time)
            if strength:
                active.append((plant, plant.position(time, self.travel), strength))
        if not active:
            return FootFrame(base_translation, {})
        peak_load = max(plant.load for plant, _, _ in active)
        peak_strength = max(strength for _, _, strength in active)
        loads = {plant.chain: (plant.load / peak_load) * (strength / peak_strength)
                 for plant, _, strength in active}
        load_sum = math.fsum(loads.values())
        targets = {
            plant.chain: FootTarget(plant.part, position, plant.orientation, strength,
                                    loads[plant.chain] / load_sum)
            for plant, position, strength in active
        }
        bx, by, bz = base_translation
        dx, dy = self._shift(active, targets, joint_positions, bx, by)
        dz = _height_offset(active, joint_positions, (bx + dx, by + dy, bz),
                            chain_reach, self.pelvis_height)
        return FootFrame((bx + dx, by + dy, bz + dz), targets)

    def _shift(self, active, targets, joint_positions, bx, by):
        if not self.pelvis_shift:
            return (0.0, 0.0)
        support_center = [math.fsum(t.position[axis] * t.load_fraction for t in targets.values())
                          for axis in (0, 1)]
        stance_center = [math.fsum(joint_positions[root][axis] for root in self.roots)
                         / len(self.roots) for axis in (0, 1)]
        dx = support_center[0] - stance_center[0] - bx
        dy = support_center[1] - stance_center[1] - by
        magnitude = math.hypot(dx, dy)
        if not magnitude:
            return (0.0, 0.0)
        strength = max(weight for _, _, weight in active)
        scale = strength * min(1.0, self.pelvis_shift / magnitude)
        return (dx * scale, dy * scale)


def _height_offset(active, positions, translation, chain_reach, cap):
    if not cap:
        return 0.0
    intervals = []
    for plant, target, strength in active:
        hip = tuple(a + b for a, b in zip(positions[plant.root], translation))
        x, y, z = subtract(target, hip)
        minimum, maximum = chain_reach[plant.chain]
        horizontal_sq = x*x + y*y
        lower_radius = math.sqrt(max(0.0, minimum*minimum - horizontal_sq))
        upper_radius = math.sqrt(max(0.0, maximum*maximum - horizontal_sq))
        # A planted foot is below the hip. Preserve the upper branch of the
        # feasible range so the pelvis never crosses the ankle to reach it.
        low, high = z + lower_radius, z + upper_radius
        # Relax the height constraint continuously as each foot releases.
        low = -cap + (max(-cap, min(cap, low)) + cap) * strength
        high = cap + (min(cap, max(-cap, high)) - cap) * strength
        intervals.append((low, high, strength * plant.load))
    low = max(lo for lo, _, _ in intervals)
    high = min(hi for _, hi, _ in intervals)
    if low <= high:
        return max(low, min(high, 0.0))
    # Conflicting reaches: minimize the weighted squared distance to the
    # feasible intervals. Its derivative is monotone and bracketed here.
    for _ in range(32):
        midpoint = (low + high) / 2
        derivative = math.fsum((midpoint - max(lo, min(midpoint, hi))) * weight
                               for lo, hi, weight in intervals)
        if derivative > 0:
            low = midpoint
        else:
            high = midpoint
    return (low + high) / 2


def prepare_foot_ik(spec, triangles, rig, chain_joints, sample_joints, *, ground=None):
    """Precompute anchors from the rigid ground geometry bound to each ankle."""
    ankle_joints = {chain_joints[contact["chain"]][-1] for contact in spec["contacts"]}
    foot_parts = {contact["part"] for contact in spec["contacts"]}
    for part in ground or ():
        if rig.bindings[part] in ankle_joints and part not in rig.skin_chains:
            foot_parts.add(part)
    vertices = {ankle: set() for ankle in ankle_joints}
    for part, _, points in triangles:
        if part in foot_parts:
            vertices[rig.bindings[part]].update(points)
    samples = {}
    bottoms = {}
    plants = []
    for contact in sorted(spec["contacts"], key=lambda value: (value["chain"], value["start"])):
        chain, part, anchor = (contact[key] for key in ("chain", "part", "anchor"))
        joints = chain_joints[chain]
        if anchor not in samples:
            samples[anchor] = sample_joints(anchor)
        ankle_joint = joints[-1]
        ankle = samples[anchor][ankle_joint]
        orientation = tuple(contact.get("orientation", _ZERO))
        bottom_key = (ankle_joint, orientation)
        if bottom_key not in bottoms:
            foot = vertices[ankle_joint]
            if not foot:
                fail(_PATH, "Contact part missing from mesh")
            bind_pivot = rig.joints[ankle_joint].pivot
            bottoms[bottom_key] = min(rotate_xyz(subtract(vertex, bind_pivot), orientation)[2]
                                      for vertex in foot)
        plants.append(_Plant(chain, part, joints[0], contact["start"], contact["end"],
                             anchor, contact["blend"], contact.get("load", 1.0),
                             (ankle[0], ankle[1], -bottoms[bottom_key]), orientation))
    roots = tuple(sorted({plant.root for plant in plants}))
    ground_geometry = {}
    for plant in plants:
        if plant.chain not in ground_geometry:
            ankle = chain_joints[plant.chain][-1]
            ground_geometry[plant.chain] = (ankle, tuple(sorted(vertices[ankle])))
    return _FootPlan(tuple(plants), roots, spec.get("maxPelvisHeight", 0.0),
                     spec.get("maxPelvisShift", 0.0), tuple(spec.get("cycleTravel", _ZERO)),
                     ground_geometry)
