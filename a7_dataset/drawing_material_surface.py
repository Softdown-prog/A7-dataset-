"""Local 2.5D surface mapping along a quadratic centerline."""
import math

from . import drawing_lab as dl


def frame(axis, radii):
    if not isinstance(axis,list) or len(axis)!=3:
        raise ValueError("surface axis requires three quadratic Bezier control points")
    a,b,c=map(dl.pair,axis)
    ra,rb=dl.pair(radii)
    if not 1<=ra<=128 or not 1<=rb<=128:
        raise ValueError("surface radii must be 1 to 128 pixels")
    dx,dy=c[0]-a[0],c[1]-a[1]
    chord=math.hypot(dx,dy)
    if not max(ra,rb)<=chord<=1024:
        raise ValueError("surface chord must be at least the larger radius")
    fraction=((b[0]-a[0])*dx+(b[1]-a[1])*dy)/(chord*chord)
    if not .1<=fraction<=.9:
        raise ValueError("surface control point must progress along the chord")
    vx,vy=2*(b[0]-a[0]),2*(b[1]-a[1])
    ax,ay=2*(c[0]-2*b[0]+a[0]),2*(c[1]-2*b[1]+a[1])
    accel2=ax*ax+ay*ay
    t=max(0,min(1,-(vx*ax+vy*ay)/accel2)) if accel2 else 0
    min_speed=math.hypot(vx+t*ax,vy+t*ay)
    curvature=abs(vx*ay-vy*ax)/(min_speed**3)
    if max(ra,rb)*curvature>=.8:
        raise ValueError("surface bends too tightly for the chosen radii")
    return a,b,c,ra,rb,vx,vy,ax,ay


def project(spec,u,t):
    a,b,c,ra,rb,vx,vy,ax,ay=spec
    q=1-t
    x=q*q*a[0]+2*q*t*b[0]+t*t*c[0]
    y=q*q*a[1]+2*q*t*b[1]+t*t*c[1]
    tx,ty=vx+t*ax,vy+t*ay
    length=math.hypot(tx,ty)
    blend=t*t*(3-2*t)
    radius=ra+(rb-ra)*blend
    across=radius*math.sin(math.pi*(u-.5))
    return [round(x-ty/length*across,6),round(y+tx/length*across,6)]


def _clip(points):
    """Clip the UV polygon to the unit rectangle before nonlinear projection."""
    out=[list(p) for p in points]
    for k,bound,sign in ((0,0,1),(0,1,-1),(1,0,1),(1,1,-1)):
        if not out:
            break
        new=[]
        prev=out[-1]
        prev_in=sign*(prev[k]-bound)>=0
        for cur in out:
            inside=sign*(cur[k]-bound)>=0
            if inside!=prev_in:
                t=(bound-prev[k])/(cur[k]-prev[k])
                hit=[prev[j]+t*(cur[j]-prev[j]) for j in range(2)]
                hit[k]=bound
                new.append(hit)
            if inside:
                new.append(cur)
            prev,prev_in=cur,inside
        out=new
    clean=[]
    for p in out:
        if not clean or p!=clean[-1]:
            clean.append(p)
    if len(clean)>1 and clean[0]==clean[-1]:
        clean.pop()
    return clean


def map_accent(points,spec,detail_scale):
    mx=sum(p[0] for p in points)/len(points)
    my=sum(p[1] for p in points)/len(points)
    clipped=_clip([[mx+(u-mx)*detail_scale,my+(v-my)*detail_scale] for u,v in points])
    if len(clipped)<3:
        raise ValueError("material accent outside surface")
    # Subdivide long edges before projection to preserve curved ribbons.
    # At most 64 vertices, the existing Drawing Lab polygon budget.
    edges=list(zip(clipped,clipped[1:]+clipped[:1]))
    counts=[max(1,math.ceil(math.dist(a,b)/.08)) for a,b in edges]
    while sum(counts)>64:
        i=max(range(len(counts)),key=lambda i:counts[i])
        if counts[i]<=1:
            raise ValueError("surface polygon budget exceeded")
        counts[i]-=1
    out=[]
    for (a,b),n in zip(edges,counts):
        for i in range(n):
            t=i/n
            p=project(spec,a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t)
            if not out or p!=out[-1]:
                out.append(p)
    if len(out)>1 and out[0]==out[-1]:
        out.pop()
    if len(out)<3 or abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(out,out[1:]+out[:1])))<1e-6:
        raise ValueError("degenerate projected material accent")
    return out
