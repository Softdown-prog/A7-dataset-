"""Optional horizontal contact anchoring for in-place, pre-rendered clips.

One rigid support part at a time. Smooth entry/exit prevents a hard root
translation jump at a contact change. This is not a leg IK solver.
"""
import math

from .volume_validation import array, fields, number, fail


def validate_contacts(contacts, ground, rig):
    previous = 0
    for i, contact in enumerate(array(contacts, "clip.footContacts", 1, 32)):
        path = f"clip.footContacts[{i}]"
        data = fields(contact, path, {"part", "start", "end", "anchor", "blend"}, set())
        part = data["part"]
        if not isinstance(part, str) or part not in ground:
            fail(path+".part", "Contact part must be in groundParts")
        if part in rig.skin_chains:
            fail(path+".part", "Contact part must have a rigid binding")
        for key in ("start", "end", "anchor", "blend"):
            number(data[key], path+"."+key, 0, 1)
        start, end, anchor, blend = (data[k] for k in ("start", "end", "anchor", "blend"))
        if start < previous or end <= start:
            fail(path, "Contacts must be ordered, nonoverlapping and nonempty")
        if not 0 < blend < (end-start)/2:
            fail(path+".blend", "Expected positive blend shorter than half the contact")
        if not start+blend <= anchor <= end-blend:
            fail(path+".anchor", "Anchor must be in the full-contact interval")
        previous = end


def center_xy(triangles, part):
    """Centroid of unique bind/posed vertices, independent of face repetition."""
    vertices = sorted({v for name, _, vs in triangles if name == part for v in vs})
    if not vertices:
        raise ValueError("Contact part missing from posed mesh")
    return tuple(math.fsum(v[i] for v in vertices)/len(vertices) for i in (0, 1))


def contact_offset(posed, time, contacts, anchors):
    for contact, anchor in zip(contacts, anchors, strict=True):
        start, end, blend = (contact[k] for k in ("start", "end", "blend"))
        if not start < time < end:
            continue
        t = min(1., (time-start)/blend, (end-time)/blend)
        weight = t*t*(3-2*t)
        xy = center_xy(posed, contact["part"])
        return tuple((a-b)*weight for a, b in zip(anchor, xy))
    return (0, 0)
