"""Deterministic rigid and optionally skinned hierarchy for volumetric mesh animation.

All pivots are expressed in the bind mesh's coordinates (Z up).
Local rotations use the existing XYZ Euler convention; parent transforms
are composed after child transforms. No renderer or game-specific state.
"""
from dataclasses import dataclass
import math

from .volume_ik_rig import PoseState
from .volume_skin import SkinChain


@dataclass(frozen=True)
class Joint:
    name: str
    pivot: tuple
    parent: str | None = None


def vec(value):
    if len(value) != 3 or any(type(x) not in (int, float) or not math.isfinite(x) for x in value):
        raise ValueError("Expected three finite numbers")
    return tuple(value)


class Rig:
    def __init__(self, joints, bindings, *, skin_chains=None, ik_chains=None,
                 equipment_contacts=None):
        self.joints = {}
        for joint in joints:
            if not isinstance(joint.name, str) or not joint.name or joint.name in self.joints:
                raise ValueError("Invalid or duplicate joint")
            self.joints[joint.name] = Joint(joint.name, vec(joint.pivot), joint.parent)
        if not self.joints:
            raise ValueError("Empty rig")
        self.bindings = dict(bindings)
        self.chains = {}
        for name in self.joints:
            chain = []
            current = name
            while current is not None:
                if current in chain or current not in self.joints:
                    raise ValueError("Cyclic or unknown joint parent")
                chain.append(current)
                current = self.joints[current].parent
            self.chains[name] = tuple(chain)
        if any(j not in self.joints for j in self.bindings.values()):
            raise ValueError("Unknown binding joint")
        self.skin_chains = {}
        for part, names in (skin_chains or {}).items():
            if part not in self.bindings:
                raise ValueError("Unknown skin part")
            self.skin_chains[part] = SkinChain(names, self.joints, self.bindings[part])
        self.ik_chains = dict(ik_chains or {})
        self.equipment_contacts = dict(equipment_contacts or {})
        drivers = {}
        for name, chain in self.ik_chains.items():
            for joint in chain.joints:
                if joint not in self.joints or joint in drivers:
                    raise ValueError("IK chains must use known, independent joints")
                drivers[joint] = name
            for a, b in zip(chain.joints, chain.joints[1:]):
                if self.joints[b].parent != a:
                    raise ValueError("IK chain must follow direct parent links")
                if math.dist(self.joints[a].pivot, self.joints[b].pivot) < 1e-8:
                    raise ValueError("Degenerate IK segment")
        self.ik_dependencies = {
            name: {drivers[joint] for joint in self.chains[chain.joints[0]][1:]
                   if joint in drivers}
            for name, chain in self.ik_chains.items()
        }
        for item in self.equipment_contacts.values():
            if item.part not in self.bindings or item.part in self.skin_chains:
                raise ValueError("Equipment socket must be on a rigid mesh part")
            if item.joint not in self.joints:
                raise ValueError("Unknown equipment effector joint")
            if item.chain is not None:
                if (item.chain not in self.ik_chains
                        or item.joint != self.ik_chains[item.chain].joints[-1]):
                    raise ValueError("Equipment effector must be the chain terminal")
                owner = self.bindings[item.part]
                self.ik_dependencies[item.chain].update(drivers[joint]
                                                        for joint in self.chains[owner]
                                                        if joint in drivers)
        pending = self.ik_dependencies.copy()
        order = []
        while pending:
            ready = sorted(name for name, dependencies in pending.items()
                           if not dependencies & pending.keys())
            if not ready:
                raise ValueError("Cyclic equipment or IK dependencies")
            for name in ready:
                del pending[name]
            order.extend(ready)
        self.ik_order = tuple(order)

    def pose_state(self, rotations=None):
        rotations = dict(rotations or {})
        if rotations.keys() - self.joints.keys():
            raise ValueError("Unknown animated joint")
        rotations = {name: vec(v) for name, v in rotations.items()}
        # An explicit zero rotation must be exactly the same as omission.
        # Avoid subtracting and re-adding a pivot, which introduces roundoff.
        rotations = {name: v for name, v in rotations.items() if any(v)}
        return PoseState(self, rotations)

    def pose(self, triangles, rotations=None, translation=(0, 0, 0), *, state=None):
        """Return new triangles; retain part/material identity and mesh topology."""
        if state is None:
            state = self.pose_state(rotations)
        elif state.rig is not self or rotations is not None:
            raise ValueError("Use one pose state from this rig or supply rotations")
        offset = vec(translation)
        triangles = list(triangles)
        if {name for name, _, _ in triangles} != self.bindings.keys():
            raise ValueError("Every mesh part must have exactly one binding")
        cache = {}

        def transform(part, point):
            key = (part, point)
            if key in cache:
                return cache[key]
            skin = self.skin_chains.get(part)
            if skin is None or not (state.rotations or state.overrides):
                p = state.point(self.bindings[part], point)
            else:
                weighted = [(state.point(joint, point), weight)
                            for joint, weight in skin.weights(point)]
                first = weighted[0][0]
                # Preserve exact rigid/neutral poses, including shared parent motion.
                p = first if all(v == first for v, _ in weighted) else tuple(
                    sum(v[i]*w for v, w in weighted) for i in range(3))
            p = tuple(x+y for x, y in zip(p, offset))
            cache[key] = p
            return p

        return [(part, material, tuple(transform(part, p) for p in vertices))
                for part, material, vertices in triangles]
