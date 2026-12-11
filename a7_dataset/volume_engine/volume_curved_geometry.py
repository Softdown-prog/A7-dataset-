"""Native indexed icospheres and cubic Bezier sweeps (no Blender dependency)."""
import math

from .volume_geometry import normalize, subtract, sweep_rings


def icosphere(subdivisions):
    """Unit icosphere: level 1 is 20 faces; each level quadruples face count.

    Shared edge midpoints are projected onto the sphere once per level.
    This fixes topology independently of shading or source-specific orientation.
    """
    phi = (1 + math.sqrt(5)) / 2
    vertices = [normalize(v) for v in (
        (-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0),
        (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi),
        (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1))]
    faces = [(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),
             (1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
             (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),
             (4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    for _ in range(subdivisions - 1):
        cache = {}

        def midpoint(a, b):
            key = tuple(sorted((a, b)))
            if key not in cache:
                cache[key] = len(vertices)
                vertices.append(normalize(tuple(x + y for x, y in zip(vertices[a], vertices[b]))))
            return cache[key]

        next_faces = []
        for a, b, c in faces:
            ab, bc, ca = midpoint(a, b), midpoint(b, c), midpoint(c, a)
            next_faces.extend(((a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)))
        faces = next_faces
    return vertices, faces


def automatic_handles(points):
    """Deterministic chord-length cubic handles with C1 tangent directions.

    Native automatic policy: tangent is the normalized sum of incident unit
    chords; each handle length is one third of the corresponding chord.
    Exact Blender AUTO-handle parity is intentionally not claimed.
    """
    segments = [subtract(b, a) for a, b in zip(points, points[1:])]
    lengths = [math.hypot(*v) for v in segments]
    unit = [normalize(v) for v in segments]
    left, right = [], []
    for i, p in enumerate(points):
        before = unit[max(0, i - 1)]
        after = unit[min(i, len(unit) - 1)]
        candidate = tuple(a + b for a, b in zip(before, after))
        # A cusp has no unique automatic tangent. Require explicit handles.
        if math.hypot(*candidate) < 1e-10:
            raise ValueError("Bezier cusp requires explicit handles")
        tangent = normalize(candidate)
        a = lengths[max(0, i - 1)] / 3
        b = lengths[min(i, len(lengths) - 1)] / 3
        left.append(tuple(x - a * d for x, d in zip(p, tangent)))
        right.append(tuple(x + b * d for x, d in zip(p, tangent)))
    return left, right


def sample_bezier(points, radii, resolution, left=None, right=None):
    """Sample all cubic segments, preserving every knot and its exact radius.

    Radius is linearly interpolated per segment. Explicit handles are absolute
    world coordinates; otherwise the documented native automatic policy applies.
    """
    if left is None and right is None:
        left, right = automatic_handles(points)
    elif left is None or right is None:
        raise ValueError("Bezier handles must be supplied in pairs")
    sampled, widths = [tuple(points[0])], [radii[0]]
    for i in range(len(points) - 1):
        a, b, c, d = points[i], right[i], left[i + 1], points[i + 1]
        for k in range(1, resolution + 1):
            t = k / resolution
            u = 1 - t
            sampled.append(tuple(u**3*x + 3*u*u*t*y + 3*u*t*t*z + t**3*w
                                 for x,y,z,w in zip(a,b,c,d)))
            widths.append((1-t)*radii[i] + t*radii[i+1])
    return sampled, widths


def bezier_tube(points, radii, resolution, bevel_resolution, *,
                fill_caps=True, left=None, right=None):
    path, widths = sample_bezier(points, radii, resolution, left, right)
    # Native cross section; equivalence to Blender's bevel tessellation/frame
    # and radius interpolation remains a separate source parity requirement.
    sides = 4 * (bevel_resolution + 1)
    return sweep_rings(path, widths, sides, fill_caps=fill_caps)
