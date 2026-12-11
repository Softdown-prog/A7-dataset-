"""Exact-grid rectangle algebra and elementary boundary intersections."""
import math
from fractions import Fraction as Q

GRID = 1000
BOOL = ('union', 'intersection', 'difference', 'xor')


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def ints(v, n):
    require(isinstance(v, list) and len(v) == n and all(type(x) is int and 0 <= x <= GRID for x in v), 'invalid grid coordinates')
    return v


def sub(a, b):
    return tuple(x-y for x,y in zip(a,b))


def cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def at(p, u, t):
    return [Q(x)+t*y for x,y in zip(p,u)]


def rational(p):
    return [[Q(x).numerator,Q(x).denominator] for x in p]


def segments(a, b):
    require(isinstance(a,list) and isinstance(b,list) and len(a)==len(b)==2,'invalid segments')
    p,e = [ints(v,2) for v in a]; q,f = [ints(v,2) for v in b]
    u,v,w = sub(e,p),sub(f,q),sub(q,p)
    require(any(u) and any(v),'zero length segment')
    d = cross(u,v)
    def out(kind, pts=()):
        return {'kind':kind,'points_rational':[rational(x) for x in pts]}
    if d:
        t,s = Q(cross(w,v),d),Q(cross(w,u),d)
        if 0<=t<=1 and 0<=s<=1:
            return {**out('point',[at(p,u,t)]),'parameter_a':[t.numerator,t.denominator],'parameter_b':[s.numerator,s.denominator]}
        return out('none')
    if cross(w,u):
        return out('parallel_disjoint')
    k = 0 if abs(u[0])>=abs(u[1]) else 1
    ends = sorted((Q(q[k]-p[k],u[k]),Q(f[k]-p[k],u[k])))
    lo,hi = max(Q(0),ends[0]),min(Q(1),ends[1])
    if lo>hi: return out('collinear_disjoint')
    if lo==hi: return out('point',[at(p,u,lo)])
    return out('overlap',[at(p,u,lo),at(p,u,hi)])


def circle(c):
    require(isinstance(c,dict) and set(c)=={'center','radius'},'invalid circle fields')
    p=ints(c['center'],2);r=c['radius']
    require(type(r) is int and r>0 and all(r<=x<=GRID-r for x in p),'invalid circle bounds')
    return p,r


def circles(a,b):
    p,r=circle(a);q,s=circle(b);dx,dy=sub(q,p);d2=dx*dx+dy*dy
    if d2==0: return {'kind':'coincident' if r==s else 'contained','points_grid':[]}
    if d2>(r+s)**2: return {'kind':'disjoint','points_grid':[]}
    if d2<(r-s)**2: return {'kind':'contained','points_grid':[]}
    t=Q(d2+r*r-s*s,2*d2);mx,my=at(p,(dx,dy),t)
    if d2 in ((r+s)**2,(r-s)**2): return {'kind':'tangent','points_grid':[[float(mx),float(my)]]}
    k=math.sqrt(float(Q(r*r,d2)-t*t))
    return {'kind':'cross','points_grid':[[float(mx)+dy*k,float(my)-dx*k],[float(mx)-dy*k,float(my)+dx*k]]}


def rectangle(r):
    x,y,X,Y=ints(r,4);require(x<X and y<Y,'degenerate rectangle');return r


def area(r):
    x,y,X,Y=rectangle(r);return (X-x)*(Y-y)


def overlap(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))


def region(op,a,b):
    require(op in BOOL,'unknown boolean operation');rectangle(a);rectangle(b)
    xs=sorted({a[0],a[2],b[0],b[2]});ys=sorted({a[1],a[3],b[1],b[3]})
    cells=[]
    for x,X in zip(xs,xs[1:]):
        for y,Y in zip(ys,ys[1:]):
            # Every cell lies entirely inside or outside each operand.
            u=a[0]<=x and X<=a[2] and a[1]<=y and Y<=a[3]
            v=b[0]<=x and X<=b[2] and b[1]<=y and Y<=b[3]
            if {'union':u or v,'intersection':u and v,'difference':u and not v,'xor':u!=v}[op]:
                cells.append([x,y,X,Y])
    return {'cells_grid':cells,'program':{'schema':'A7_CANVAS_GEOMETRY_V1','coordinates':'normalized_xy_y_down','commands':[{'op':'rect','args':[x/GRID,y/GRID,(X-x)/GRID,(Y-y)/GRID]} for x,y,X,Y in cells]},'fill_rule':'nonzero','representation':'nonoverlapping_rectangular_partition'}


def solve(source):
    """Only operands and operation; no target, scenario or seed."""
    require(isinstance(source,dict) and source.get('grid')==GRID and type(source['grid']) is int,'invalid grid')
    op=source.get('operation')
    kind='rect' if op in BOOL else 'segment' if op=='segment_relation' else 'circle' if op=='circle_boundary_relation' else None
    require(kind is not None,'unknown operation')
    a,b='a_'+kind+'_grid','b_'+kind+'_grid'
    require(set(source)=={'operation','grid',a,b},'invalid source fields')
    return region(op,source[a],source[b]) if kind=='rect' else segments(source[a],source[b]) if kind=='segment' else circles(source[a],source[b])
