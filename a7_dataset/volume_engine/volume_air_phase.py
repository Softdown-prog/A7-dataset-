"""Opt-in airborne intervals for in-place volumetric animation clips.

Height is in recipe mesh units, above the existing grounded pose. The
parabolic arc has zero height at takeoff and landing. This is not leg IK
or world-space velocity synchronization.
"""
from .volume_validation import array, fields, number, fail


def validate_air_phases(phases, contacts, frame_count, loop):
    previous = 0
    denominator = frame_count if loop else frame_count - 1
    for i, phase in enumerate(array(phases, "clip.airPhases", 1, 32)):
        path = f"clip.airPhases[{i}]"
        data = fields(phase, path, {"start", "end", "height"}, set())
        number(data["start"], path+".start", 0, 1)
        number(data["end"], path+".end", 0, 1)
        number(data["height"], path+".height", 0, 10, exclusive_low=True)
        start, end = data["start"], data["end"]
        if start < previous or end <= start:
            fail(path, "Air phases must be ordered, nonoverlapping and nonempty")
        if any(start < c["end"] and c["start"] < end for c in contacts):
            fail(path, "Air phase overlaps a foot contact")
        if not any(start < j/denominator < end for j in range(frame_count)):
            fail(path, "Air phase must contain an exported airborne frame")
        previous = end


def air_height(time, phases):
    """Sample a validated timeline; shared phase endpoints are grounded."""
    for phase in phases:
        start, end = phase["start"], phase["end"]
        if start < time < end:
            t = (time-start)/(end-start)
            return 4 * phase["height"] * t * (1-t)
    return 0
