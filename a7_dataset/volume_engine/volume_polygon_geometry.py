"""Planar simple-polygon triangulation and closed solidification."""
import math
from .volume_geometry import cross, normalize, subtract


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def turn(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def intersects(a,b,c,d,eps):
    t,u,v,w = turn(a,b,c),turn(a,b,d),turn(c,d,a),turn(c,d,b)
    if ((t>eps and u< -eps) or (t< -eps and u>eps)) and (
            (v>eps and w< -eps) or (v< -eps and w>eps)):
        return True

    def on(p,q,r,s):
        return abs(s)<=eps and all(min(p[i],q[i])-math.sqrt(eps)<=r[i]<=
                                  max(p[i],q[i])+math.sqrt(eps) for i in (0,1))
    return on(a,b,c,t) or on(a,b,d,u) or on(c,d,a,v) or on(c,d,b,w)


def polygon_solid(points, thickness, offset=0):
    """Ear clipping of an arbitrary oriented, simple planar polygon.

    The input order determines its normal, with centered thickness by default.
    Every source vertex is retained. Non-planarity and self-intersection are
    reported instead of flattening, repairing or replacing the polygon.
    """
    pts = [tuple(p) for p in points]
    n = len(pts)
    if len(set(pts)) != n:
        raise ValueError("Polygon has repeated vertices")
    origin = pts[0]
    rel = [subtract(p,origin) for p in pts]
    span = max(math.hypot(*p) for p in rel)
    if span <= 1e-10:
        raise ValueError("Degenerate polygon extent")
    # Normalize coordinates for robust scale-relative predicates.
    rel = [tuple(x/span for x in p) for p in rel]
    normal = normalize(tuple(sum(cross(a,b)[i] for a,b in zip(rel,rel[1:]+rel[:1]))
                             for i in range(3)))
    if any(abs(dot(p,normal)) > 1e-8 for p in rel):
        raise ValueError("Nonplanar polygon requires native nonplanar solidification")
    u = normalize(rel[1])
    v = cross(normal,u)
    plane = [(dot(p,u),dot(p,v)) for p in rel]
    eps = 1e-12
    for i in range(n):
        if math.dist(plane[i],plane[(i+1)%n]) <= 1e-8:
            raise ValueError("Degenerate polygon edge")
        for j in range(i+1,n):
            if j==i+1 or (i==0 and j==n-1):
                continue
            if intersects(plane[i],plane[(i+1)%n],plane[j],plane[(j+1)%n],eps):
                raise ValueError("Self-intersecting polygon requires explicit fill rule")
    remaining = list(range(n))
    faces = []
    while len(remaining)>3:
        for k,b in enumerate(remaining):
            a,c = remaining[k-1],remaining[(k+1)%len(remaining)]
            if turn(plane[a],plane[b],plane[c])<=eps:
                continue
            if any(all(t>=-eps for t in (turn(plane[a],plane[b],plane[q]),
                    turn(plane[b],plane[c],plane[q]),turn(plane[c],plane[a],plane[q])))
                   for q in remaining if q not in (a,b,c)):
                continue
            faces.append((a,b,c))
            remaining.pop(k)
            break
        else:
            raise ValueError("Polygon could not be triangulated without dropping vertices")
    a,b,c = remaining
    if turn(plane[a],plane[b],plane[c])<=eps:
        raise ValueError("Degenerate final polygon triangle")
    faces.append((a,b,c))
    low = thickness*(offset-1)/2
    high = thickness*(offset+1)/2
    vertices = [tuple(x+distance*d for x,d in zip(p,normal))
                for distance in (low,high) for p in pts]
    result = [(c,b,a) for a,b,c in faces]+[(a+n,b+n,c+n) for a,b,c in faces]
    for i in range(n):
        j = (i+1)%n
        result.extend(((i,j,j+n),(i,j+n,i+n)))
    return vertices,result


def beveled_polygon_solid(points, thickness, bevel, offset=0, segments=1):
    """Equal-width planar inset with straight or circular-profile cap transitions.

    Strict convexity and noncollapsed offset edges are required. The middle
    section retains every original vertex; no automatic width correction.
    """
    if type(bevel) not in (int,float) or not math.isfinite(bevel) or not 0 < bevel < thickness/2:
        raise ValueError("Bevel must be positive and smaller than half thickness")
    if type(segments) is not int or not 1 <= segments <= 8:
        raise ValueError("Bevel segments must be 1..8")
    # Reuse the legacy planarity, simplicity and triangulation checks.
    _, cap_faces = polygon_solid(points, thickness, offset)
    pts = [tuple(p) for p in points]
    n = len(pts)
    origin = pts[0]
    rel = [subtract(p,origin) for p in pts]
    span = max(math.hypot(*p) for p in rel)
    rel = [tuple(x/span for x in p) for p in rel]
    normal = normalize(tuple(sum(cross(a,b)[i] for a,b in zip(rel,rel[1:]+rel[:1]))
                             for i in range(3)))
    u = normalize(rel[1])
    v = cross(normal,u)
    plane = [(dot(p,u),dot(p,v)) for p in rel]
    eps = 1e-12
    if any(turn(plane[i-1],plane[i],plane[(i+1)%n]) <= eps for i in range(n)):
        raise ValueError("Bevel requires a strictly convex polygon")
    inward = []
    for a,b in zip(plane,plane[1:]+plane[:1]):
        dx,dy = b[0]-a[0],b[1]-a[1]
        length = math.hypot(dx,dy)
        inward.append((-dy/length,dx/length))
    width = bevel/span
    inset = []
    for i,p in enumerate(plane):
        a,b = inward[i-1],inward[i]
        denom = 1+dot(a,b)
        if denom <= eps:
            raise ValueError("Bevel offset is ill conditioned")
        inset.append(tuple(p[k]+width*(a[k]+b[k])/denom for k in range(2)))
    # Every corner must remain inside all shifted half-planes. Adjacent
    # edges must keep their orientation and a nonzero length.
    for i,p in enumerate(inset):
        if any(dot(subtract(p,q),m) < width-1e-10 for q,m in zip(plane,inward)):
            raise ValueError("Bevel exceeds the convex inset domain")
        edge = subtract(inset[(i+1)%n],p)
        original_edge = subtract(plane[(i+1)%n],plane[i])
        if dot(edge,original_edge) <= 1e-8*math.hypot(*original_edge):
            raise ValueError("Bevel collapses or reverses an edge")
        if turn(inset[i-1],p,inset[(i+1)%n]) <= eps:
            raise ValueError("Bevel collapses a corner")
    # Original cap triangulation remains valid on the corresponding convex inset.
    inner = [tuple(origin[k]+span*(x*u[k]+y*v[k]) for k in range(3)) for x,y in inset]
    low = thickness*(offset-1)/2
    high = thickness*(offset+1)/2
    lower = [(inner,low)]
    upper = [(pts,high-bevel)]
    # At the cap the tangent is in-plane, at the shoulder it is axial.
    # Endpoints are exact, preserving the original one-segment chamfer.
    for k in range(1,segments):
        theta = math.pi*k/(2*segments)
        f = math.sin(theta)
        depth = bevel*(1-math.cos(theta))
        ring = [tuple(a+(b-a)*f for a,b in zip(p,q)) for p,q in zip(inner,pts)]
        lower.append((ring,low+depth))
    lower.append((pts,low+bevel))
    for ring,d in reversed(lower[1:-1]):
        upper.append((ring,high-(d-low)))
    upper.append((inner,high))
    rings = lower+upper
    vertices = [tuple(x+d*m for x,m in zip(p,normal))
                for ring,d in rings for p in ring]
    if len(set(vertices)) != len(rings)*n:
        raise ValueError("Bevel vertices collapse at numeric precision")
    result = list(cap_faces[:n-2])
    result.extend(tuple(i+(len(rings)-2)*n for i in face) for face in cap_faces[n-2:2*(n-2)])
    for ring in range(len(rings)-1):
        for i in range(n):
            a,b = ring*n+i,ring*n+(i+1)%n
            result.extend(((a,b,b+n),(a,b+n,a+n)))
    for a,b,c in result:
        e,f=subtract(vertices[b],vertices[a]),subtract(vertices[c],vertices[a])
        if math.hypot(*cross(e,f)) <= 0:
            raise ValueError("Degenerate bevel face")
    return vertices,result
