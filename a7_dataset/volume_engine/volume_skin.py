"""Optional linear-blend skinning along a chain of bind-space joint pivots.

The closest segment of the bind-space polyline supplies two normalized
weights. Identical bind vertices always receive identical weights.
"""
from .volume_geometry import subtract


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


class SkinChain:
    def __init__(self, names, joints, base):
        if not isinstance(names, (tuple, list)) or not 2 <= len(names) <= 64:
            raise ValueError("Skin chain requires 2..64 joints")
        if any(not isinstance(n, str) or n not in joints for n in names):
            raise ValueError("Unknown skin joint")
        if names[0] != base or len(set(names)) != len(names):
            raise ValueError("Skin chain must start at binding joint and contain unique joints")
        self.segments = []
        for a, b in zip(names, names[1:]):
            if joints[b].parent != a:
                raise ValueError("Skin chain must follow direct parent links")
            start = joints[a].pivot
            axis = subtract(joints[b].pivot, start)
            length2 = dot(axis, axis)
            if length2 < 1e-12:
                raise ValueError("Degenerate skin segment")
            self.segments.append((a, b, start, axis, length2))

    def weights(self, point):
        best = None
        for a, b, start, axis, length2 in self.segments:
            delta = subtract(point, start)
            t = max(0.0, min(1.0, dot(delta, axis)/length2))
            distance = sum((x-t*y)**2 for x, y in zip(delta, axis))
            if best is None or distance < best[0]:
                best = (distance, a, b, t)
        _, a, b, t = best
        if t == 0:
            return ((a, 1.0),)
        if t == 1:
            return ((b, 1.0),)
        return ((a, 1-t), (b, t))
