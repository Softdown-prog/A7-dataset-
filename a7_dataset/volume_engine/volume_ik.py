"""Deterministic positional IK in the rig's Z-up coordinate system."""

from dataclasses import dataclass
import math

from .volume_geometry import cross, subtract

Vec3 = tuple[float, float, float]
Flexion = tuple[float, float]
_EPS = 1e-10
_AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


@dataclass(frozen=True)
class IKResult:
    points: tuple[Vec3, ...]
    target_error: float
    converged: bool
    iterations: int


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _point(value):
    if len(value) != 3 or not all(_finite(component) for component in value):
        raise ValueError("IK points must have three finite coordinates")
    return tuple(value)


def _limit(value):
    if (len(value) != 2 or not all(_finite(angle) for angle in value)
            or not 0 <= value[0] <= value[1] <= 180):
        raise ValueError("IK flexion limits must satisfy 0 <= min <= max <= 180")
    return tuple(math.radians(angle) for angle in value)


def _add_scaled(point, vector, scale):
    return tuple(p + scale * v for p, v in zip(point, vector))


def _dot(first, second):
    return sum(a * b for a, b in zip(first, second))


def _unit(vector, fallback):
    length = math.hypot(*vector)
    return tuple(v / length for v in vector) if length > _EPS else fallback


def _perpendicular(axis, guide):
    projected = _add_scaled(guide, axis, -_dot(guide, axis))
    if math.hypot(*projected) > _EPS:
        return _unit(projected, None)
    basis = min(_AXES, key=lambda candidate: abs(_dot(axis, candidate)))
    return _unit(_add_scaled(basis, axis, -_dot(basis, axis)), None)


def _angle(first, second):
    return math.atan2(math.hypot(*cross(first, second)), _dot(first, second))


def flexion_degrees(first, pivot, last):
    """Measure an interior joint's flexion, with 0° straight and 180° folded."""
    incoming = _unit(subtract(pivot, first), None)
    outgoing = _unit(subtract(last, pivot), None)
    if incoming is None or outgoing is None:
        raise ValueError("Cannot measure flexion at a degenerate IK segment")
    return math.degrees(_angle(incoming, outgoing))


def _radii(upper, lower, limit):
    minimum, maximum = limit
    difference = abs(upper - lower)
    scale = 2 * math.sqrt(upper) * math.sqrt(lower)
    def radius(angle):
        if angle == 0:
            return upper + lower
        if angle == math.pi:
            return difference
        return math.hypot(difference, scale * math.cos(angle / 2))

    return radius(maximum), radius(minimum)


def two_link_reach(lengths, limit=None):
    """Return the minimum and maximum target radii for two links and a flexion interval."""
    if len(lengths) != 2 or any(not _finite(length) or length <= _EPS for length in lengths):
        raise ValueError("IK requires two positive segment lengths")
    return _radii(*lengths, (0, math.pi) if limit is None else _limit(limit))


def _clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def _rotate_in_plane(vector, axis, angle):
    # The input lies in the plane normal to the axis.
    return _add_scaled(tuple(v * math.cos(angle) for v in vector),
                       cross(axis, vector), math.sin(angle))


def _signed_angle(first, second, axis):
    sine = _dot(axis, cross(first, second))
    cosine = _dot(first, second)
    if abs(sine) <= _EPS and cosine < 0:
        return math.pi
    return math.atan2(sine, cosine)


def _pole_direction(axis, original, pole, blend):
    bend = _perpendicular(axis, original)
    if pole is None or math.hypot(*cross(axis, pole)) <= _EPS:
        return bend
    control = _perpendicular(axis, pole)
    if math.hypot(*cross(axis, original)) <= _EPS:
        return control
    return _rotate_in_plane(bend, axis, blend * _signed_angle(bend, control, axis))


def _elbow(root, upper, lower, distance, axis, bend):
    if distance == 0:
        return _add_scaled(root, bend, upper)
    along = _clamp((distance + (upper - lower) * (upper + lower) / distance) / 2,
                   -upper, upper)
    height = math.sqrt(max(0.0, (upper - along) * (upper + along)))
    return _add_scaled(_add_scaled(root, axis, along), bend, height)


def _two_link(points, lengths, goal, axis, pole, limit, blend):
    root, joint, _ = points
    upper, lower = lengths
    distance = _clamp(math.dist(root, goal), *_radii(upper, lower, limit))
    bend = _pole_direction(axis, subtract(joint, root), pole, blend)
    return root, _elbow(root, upper, lower, distance, axis, bend), _add_scaled(root, axis, distance)


def _project_segments(pose, lengths, limits, fallback, guide):
    previous = None
    for index, length in enumerate(lengths):
        direction = _unit(subtract(pose[index + 1], pose[index]), fallback[index])
        if index and limits[index - 1] is not None:
            angle = _angle(previous, direction)
            constrained = _clamp(angle, *limits[index - 1])
            if constrained != angle:
                bend = _perpendicular(previous, direction if 0 < angle < math.pi else guide)
                direction = _add_scaled(tuple(v * math.cos(constrained) for v in previous),
                                        bend, math.sin(constrained))
        pose[index + 1] = _add_scaled(pose[index], direction, length)
        previous = direction


def _orient_to_pole(pose, original, pole, blend):
    root = pose[0]
    axis = _unit(subtract(pose[-1], root), None)
    if axis is None or math.hypot(*cross(axis, pole)) <= _EPS:
        return pose
    for solved, initial in zip(pose[1:-1], original[1:-1]):
        solved_offset = subtract(solved, root)
        if math.hypot(*cross(axis, solved_offset)) > _EPS:
            bend = _perpendicular(axis, solved_offset)
            desired = _pole_direction(axis, subtract(initial, root), pole, blend)
            angle = _signed_angle(bend, desired, axis)
            rotated = [root]
            for point in pose[1:-1]:
                offset = subtract(point, root)
                along = _dot(offset, axis)
                planar = _add_scaled(offset, axis, -along)
                swung = _rotate_in_plane(planar, axis, angle)
                rotated.append(_add_scaled(_add_scaled(root, axis, along), swung, 1))
            return [*rotated, pose[-1]]
    return pose


def _finish_unconstrained(points, lengths, goal, axis):
    """Complete a legal free-chain target if FABRIK stalls near a singularity.

    Each triangle uses one link and the reachable radius of its remaining
    links. The intersection of the triangle and suffix radii bounds leaves
    a reachable goal for the next link.
    """
    reach = [(0.0, 0.0)] * len(lengths)
    total = longest = 0.0
    for index in reversed(range(1, len(lengths))):
        length = lengths[index]
        total += length
        longest = max(longest, length)
        reach[index - 1] = max(0.0, 2 * longest - total), total
    pose = [points[0]]
    for index, length in enumerate(lengths[:-1]):
        origin = pose[-1]
        aim = subtract(goal, origin)
        distance = math.hypot(*aim)
        guide = subtract(points[index + 1], origin)
        if distance <= _EPS:
            pose.append(_add_scaled(origin, _unit(guide, axis), length))
            continue
        suffix_min, suffix_max = reach[index]
        residual = _clamp(math.dist(points[index + 1], goal),
                          max(suffix_min, abs(distance - length)), min(suffix_max, distance + length))
        direction = _unit(aim, axis)
        pose.append(_elbow(origin, length, residual, distance, direction,
                           _perpendicular(direction, guide)))
    return [*pose, goal]


def _fabrik(points, lengths, goal, axis, pole, limits, blend, iterations, tolerance):
    root = points[0]
    total = sum(lengths)
    longest = max(lengths)
    minimum = max(0.0, 2 * longest - total)
    distance = math.dist(root, goal)
    free = all(limit is None or limit == (0, math.pi) for limit in limits)
    working_distance = _clamp(distance, minimum, total)
    working_goal = _add_scaled(root, axis, working_distance) if distance != working_distance else goal
    if distance >= total and all(limit is None or limit[0] == 0 for limit in limits):
        straight = [root]
        for length in lengths:
            straight.append(_add_scaled(straight[-1], axis, length))
        return straight, 0
    if minimum > 0 and distance <= minimum and free:
        folded = [root]
        for length in lengths:
            folded.append(_add_scaled(folded[-1], axis, length if length == longest else -length))
        return folded, 0

    forward = tuple(_unit(subtract(b, a), axis) for a, b in zip(points, points[1:]))
    backward = tuple(tuple(-value for value in direction) for direction in reversed(forward))
    reversed_lengths = lengths[::-1]
    reversed_limits = limits[::-1]
    guide = _pole_direction(axis, subtract(points[1], root), pole, blend)
    pose = list(points)
    _project_segments(pose, lengths, limits, forward, guide)
    best = pose.copy()
    best_error = math.dist(pose[-1], goal)
    if math.dist(pose[-1], working_goal) <= tolerance:
        return (_orient_to_pole(best, points, pole, blend) if pole is not None else best), 0

    # When both the FK chain and target lie on one line, a straight
    # initialization gives FABRIK no direction in which to bend.
    if all(math.hypot(*cross(axis, subtract(point, root))) <= _EPS for point in pose[1:]):
        elapsed = 0.0
        for index, length in enumerate(lengths[:-1], 1):
            elapsed += length
            pose[index] = _add_scaled(pose[index], guide, 0.15 * total * math.sin(math.pi * elapsed / total))

    for step in range(1, iterations + 1):
        pose[-1] = working_goal
        pose.reverse()
        _project_segments(pose, reversed_lengths, reversed_limits, backward, guide)
        pose[-1] = root
        pose.reverse()
        _project_segments(pose, lengths, limits, forward, guide)
        error = math.dist(pose[-1], goal)
        if error < best_error:
            best, best_error = pose.copy(), error
        if math.dist(pose[-1], working_goal) <= tolerance:
            break

    if free and best_error > tolerance:
        best = _finish_unconstrained(best, lengths, working_goal, axis)
    if pole is not None:
        best = _orient_to_pole(best, points, pole, blend)
    return best, step


def solve_chain(points, target, *, pole=None, limits=None, blend=1.0, iterations=32, tolerance=1e-6):
    """Solve 2–63 rigid links with deterministic analytic IK or constrained FABRIK.

    All points and the optional pole are in the same space as the target.
    Limits apply to the interior joints and measure flexion in degrees.
    The blend moves the FK tip and bend direction toward the requested
    values. A full blend enforces all limits, while partial blends smoothly
    correct FK poses that start outside their configured intervals.
    Error and convergence refer to the blended target in model units.
    """
    original = tuple(_point(point) for point in points)
    if not 3 <= len(original) <= 64:
        raise ValueError("IK requires 3..64 points")
    lengths = tuple(math.dist(a, b) for a, b in zip(original, original[1:]))
    if not math.isfinite(sum(lengths)) or min(lengths) <= _EPS:
        raise ValueError("IK requires finite, nondegenerate segments")
    target = _point(target)
    pole = _point(pole) if pole is not None else None
    if not _finite(blend) or not 0 <= blend <= 1:
        raise ValueError("IK blend must be between 0 and 1")
    if type(iterations) is not int or not 1 <= iterations <= 256:
        raise ValueError("IK iterations must be an integer between 1 and 256")
    if not _finite(tolerance) or tolerance <= 0:
        raise ValueError("IK tolerance must be positive")
    if limits is None:
        limits = (None,) * (len(original) - 2)
    if len(limits) != len(original) - 2:
        raise ValueError("IK requires one flexion interval per interior joint")
    limits = tuple(_limit(limit) if limit is not None else None for limit in limits)
    if blend == 0:
        return IKResult(original, 0.0, True, 0)
    if blend < 1:
        transition = []
        for index, limit in enumerate(limits):
            if limit is None:
                transition.append(None)
                continue
            minimum, maximum = limit
            angle = math.radians(flexion_degrees(*original[index:index + 3]))
            transition.append((min(minimum, angle + blend * (minimum - angle)),
                               max(maximum, angle + blend * (maximum - angle))))
        limits = tuple(transition)

    goal = target if blend == 1 else _add_scaled(original[-1], subtract(target, original[-1]), blend)
    root = original[0]
    axis = _unit(subtract(goal, root), None)
    if axis is None:
        axis = _unit(subtract(original[-1], root), None)
    if axis is None:
        axis = _perpendicular(_unit(subtract(original[1], root), None), _AXES[0])
    pole_direction = subtract(pole, root) if pole is not None else None
    if len(lengths) == 2:
        solved = _two_link(original, lengths, goal, axis, pole_direction, limits[0] or (0, math.pi), blend)
        steps = 0
    else:
        solved, steps = _fabrik(original, lengths, goal, axis, pole_direction, limits, blend,
                                iterations, tolerance)
    error = math.dist(solved[-1], goal)
    return IKResult(tuple(solved), error, error <= tolerance, steps)
