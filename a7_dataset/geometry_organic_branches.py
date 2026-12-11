"""Reusable planar curved branch ribbons for organic silhouettes.

Two cubic sides per half, straight axial parameter, positive width.
Existing round end caps stay unchanged. No raster or global Boolean union.
"""
import math
from .foundation_geometry import require
from .geometry_contours import add,direction,cubic,program,tube

def curved_tube(a,b,ra,rb,bend_fraction,mid_width_scale):
    require(type(bend_fraction) in (int,float) and math.isfinite(bend_fraction)
            and abs(bend_fraction)<=.15,"invalid branch bend")
    require(type(mid_width_scale) in (int,float) and math.isfinite(mid_width_scale)
            and .85<=mid_width_scale<=1.15,"invalid midpoint width")
    # Validate existing endpoints/radii and preserve the exact cap commands.
    old=tube(a,b,ra,rb)["commands"]
    t,length=direction(a,b);n=[-t[1],t[0]]
    mid=add(a,t,length/2)
    bend=length*bend_fraction
    rm=(ra+rb)*.5*mid_width_scale
    require(0<rm<length*.5,"invalid midpoint radius")
    def side(p,q,w0,w1):
        # Axial increments are 1/6 of the total chord. The transverse
        # coordinate is smoothstep between each pair of endpoints.
        axis=[(q[0]-p[0])/3,(q[1]-p[1])/3]
        return cubic(add(add(p,n,w0),axis,1),
                     add(add(q,n,w1),axis,-1),add(q,n,w1))
    # Forward positive normal side, backward negative normal side.
    # Difference of their transverse coordinates is strictly positive
    # on each half (Bernstein interpolation of positive widths).
    return program([old[0],
                    side(a,mid,ra,bend+rm),side(mid,b,bend+rm,rb),
                    *old[2:4],
                    side(b,mid,-rb,bend-rm),side(mid,a,bend-rm,-ra),
                    *old[5:]])
