"""Reusable volumetric geometry primitives (right-handed XYZ, Z up)."""
import math


def subtract(a, b):
    return tuple(x-y for x,y in zip(a,b))


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def normalize(v):
    length=math.sqrt(sum(x*x for x in v))
    if length < 1e-10:
        raise ValueError("Degenerate vector")
    return tuple(x/length for x in v)


def rotate_xyz(v, angles):
    """Euler XYZ in degrees: apply X, then Y, then Z."""
    x,y,z=v
    a,b,c=map(math.radians,angles)
    y,z=y*math.cos(a)-z*math.sin(a),y*math.sin(a)+z*math.cos(a)
    x,z=x*math.cos(b)+z*math.sin(b),-x*math.sin(b)+z*math.cos(b)
    x,y=x*math.cos(c)-y*math.sin(c),x*math.sin(c)+y*math.cos(c)
    return x,y,z


def tube(points, radii, sides=12):
    """Closed tapered polyline tube with parallel-transport-like ring frames."""
    if not 2<=len(points)<=64 or len(points)!=len(radii):
        raise ValueError("Tube expects 2..64 points and matching radii")
    if type(sides) is not int or not 6<=sides<=32:
        raise ValueError("Tube sides must be 6..32")
    if any(type(r) not in (int,float) or not math.isfinite(r) or not 0<r<=10 for r in radii):
        raise ValueError("Invalid tube radius")
    return sweep_rings(points, radii, sides)


def sweep_rings(points, radii, sides, *, fill_caps=True):
    """Internal sweep of an already sampled path; callers validate resource bounds."""
    segments=[normalize(subtract(b,a)) for a,b in zip(points,points[1:])]
    vertices=[]
    normal=None
    for i,(center,radius) in enumerate(zip(points,radii)):
        tangent=segments[0] if i==0 else segments[-1] if i==len(points)-1 else normalize(tuple(a+b for a,b in zip(segments[i-1],segments[i])))
        if normal is None:
            axis=min(((1,0,0),(0,1,0),(0,0,1)),key=lambda a:abs(sum(x*y for x,y in zip(a,tangent))))
            normal=normalize(cross(axis,tangent))
        else:
            projection=sum(x*y for x,y in zip(normal,tangent))
            candidate=tuple(x-projection*y for x,y in zip(normal,tangent))
            if sum(x*x for x in candidate)<1e-12:
                axis=min(((1,0,0),(0,1,0),(0,0,1)),key=lambda a:abs(sum(x*y for x,y in zip(a,tangent))))
                candidate=cross(axis,tangent)
            normal=normalize(candidate)
        binormal=cross(tangent,normal)
        for j in range(sides):
            angle=math.tau*j/sides
            vertices.append(tuple(c+radius*(n*math.cos(angle)+b*math.sin(angle)) for c,n,b in zip(center,normal,binormal)))
    faces=[]
    for i in range(len(points)-1):
        for j in range(sides):
            a=i*sides+j
            b=i*sides+(j+1)%sides
            c=b+sides
            d=a+sides
            faces.extend([(a,b,c),(a,c,d)])
    last=(len(points)-1)*sides
    if fill_caps:
        for j in range(1,sides-1):
            faces.extend([(0,j+1,j),(last,last+j,last+j+1)])
    return vertices,faces

def torus(major_radius, minor_radius, major_segments=32, minor_segments=12):
    """Closed ring mesh in the XY plane, with outward winding and no seam duplicates.

    Inputs are validated at the declarative recipe boundary.
    """
    vertices = []
    for i in range(major_segments):
        u = math.tau * i / major_segments
        for j in range(minor_segments):
            v = math.tau * j / minor_segments
            r = major_radius + minor_radius * math.cos(v)
            vertices.append((r * math.cos(u), r * math.sin(u), minor_radius * math.sin(v)))
    faces = []
    for i in range(major_segments):
        for j in range(minor_segments):
            a = i * minor_segments + j
            b = ((i + 1) % major_segments) * minor_segments + j
            c = ((i + 1) % major_segments) * minor_segments + (j + 1) % minor_segments
            d = i * minor_segments + (j + 1) % minor_segments
            faces.extend(((a, b, c), (a, c, d)))
    return vertices, faces


def frustum(bottom_radius, top_radius, height, sides, phase=0):
    """Closed indexed polygonal frustum along Z; zero-radius ends are single tips.

    Phase is in degrees from +X. No duplicated tips, zero-area cap triangles,
    or artificial minimum radius. Positive ring winding is counterclockwise.
    Parameters are validated by the native recipe boundary.
    """
    vertices = []
    faces = []

    def end(radius, z):
        start = len(vertices)
        if radius == 0:
            vertices.append((0, 0, z))
            return [start]
        for i in range(sides):
            angle = math.radians(phase) + math.tau * i / sides
            vertices.append((radius * math.cos(angle), radius * math.sin(angle), z))
        return list(range(start, start + sides))

    bottom = end(bottom_radius, -height / 2)
    top = end(top_radius, height / 2)
    for i in range(sides):
        j = (i + 1) % sides
        if len(bottom) == 1:
            faces.append((bottom[0], top[j], top[i]))
        elif len(top) == 1:
            faces.append((bottom[i], bottom[j], top[0]))
        else:
            faces.extend(((bottom[i], bottom[j], top[j]),
                          (bottom[i], top[j], top[i])))
    for i in range(1, sides - 1):
        if len(bottom) > 1:
            faces.append((bottom[0], bottom[i + 1], bottom[i]))
        if len(top) > 1:
            faces.append((top[0], top[i], top[i + 1]))
    return vertices, faces
