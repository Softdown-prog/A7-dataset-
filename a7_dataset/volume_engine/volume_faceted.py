"""Closed, deterministic radial-profile solids for faceted static geometry."""
import math


def validate_rings(rings):
    if not isinstance(rings, list) or not 2 <= len(rings) <= 8:
        raise ValueError('Expected 2..8 faceted rings')
    sides = None
    previous = -2
    for ring in rings:
        if not isinstance(ring, dict) or set(ring) != {'z', 'radial'}:
            raise ValueError('Invalid faceted ring fields')
        z, radial = ring['z'], ring['radial']
        if type(z) not in (int, float) or not -1 <= z <= 1 or z - previous < .02:
            raise ValueError('Faceted heights must increase by at least .02 within [-1,1]')
        if not isinstance(radial, list) or not 3 <= len(radial) <= 16:
            raise ValueError('Expected 3..16 radial samples')
        if sides is not None and len(radial) != sides:
            raise ValueError('Faceted rings must have equal sample counts')
        if any(type(v) not in (int, float) or not .05 <= v <= 1 for v in radial):
            raise ValueError('Faceted radial samples must be within [.05,1]')
        previous, sides = z, len(radial)
    return sides


def faceted(rings):
    """Local XYZ, shared angular rays, increasing Z, outward triangle winding."""
    sides = validate_rings(rings)
    vertices = [(r * math.cos(math.tau*j/sides), r * math.sin(math.tau*j/sides), ring['z'])
                for ring in rings for j,r in enumerate(ring['radial'])]
    faces = []
    for i in range(len(rings)-1):
        for j in range(sides):
            a = i*sides+j
            b = i*sides+(j+1)%sides
            c,d = b+sides,a+sides
            faces.extend(((a,b,c),(a,c,d)))
    bottom = len(vertices)
    vertices.extend(((0,0,rings[0]['z']),(0,0,rings[-1]['z'])))
    top = bottom+1
    last = (len(rings)-1)*sides
    for j in range(sides):
        k = (j+1)%sides
        faces.extend(((bottom,k,j),(top,last+j,last+k)))
    return vertices,faces
