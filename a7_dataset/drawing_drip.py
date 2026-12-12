"""Static tapered drips and detached drops using editable cubic paths."""
import math

from . import drawing_lab as dl
from .drawing_material import tone

SCHEMA = "A7_DRAWING_DRIP_V1"
FIELDS = {"schema","layer_id","source","attachment","gravity","length","width",
          "viscosity","translucency","color","light"}


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid drip recipe")
    for key in ("layer_id","source"):
        value=recipe[key]
        if key=="source" and value is None:
            continue
        if not isinstance(value,str) or not dl.ID.fullmatch(value):
            raise ValueError("invalid drip ID")
    if recipe["source"]==recipe["layer_id"]:
        raise ValueError("drip and attachment source must be distinct")
    dl.pair(recipe["attachment"])
    dl.rgb(recipe["color"])
    for key in ("gravity","light"):
        x,y=dl.pair(recipe[key])
        if math.hypot(x,y)<.001:
            raise ValueError("drip direction must be nonzero")
    length=dl.number(recipe["length"])
    width=dl.number(recipe["width"])
    if not 6<=length<=192 or not 2<=width<=48 or width>length*.75:
        raise ValueError("invalid drip length or width")
    for key in ("viscosity","translucency"):
        if not 0<=dl.number(recipe[key])<=1:
            raise ValueError("drip controls must be 0 to 1")
    return recipe


def _contains(points, point):
    """Boundary-inclusive even-odd containment on the canonical outline."""
    x,y=point
    inside=False
    for a,b in zip(points,points[1:]+points[:1]):
        dx,dy=b[0]-a[0],b[1]-a[1]
        n=dx*dx+dy*dy
        if n:
            t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/n))
            if math.hypot(x-a[0]-t*dx,y-a[1]-t*dy)<1e-5:
                return True
        if (a[1]>y)!=(b[1]>y) and x<a[0]+(y-a[1])*dx/dy:
            inside=not inside
    return inside


def _basis(recipe):
    gx,gy=recipe["gravity"]
    n=math.hypot(gx,gy)
    return gx/n,gy/n


def make_layer(recipe):
    parameters(recipe)
    x,y=recipe["attachment"]
    ux,uy=_basis(recipe)
    L=recipe["length"]
    r=recipe["width"]/2
    viscosity=recipe["viscosity"]
    start_r=r*.65 if recipe["source"] is not None else 0
    neck=r*(.18+.34*viscosity)
    # Monotone longitudinal coordinates, positive width on each side.
    # The cubic tip has a common tangent perpendicular to the flow.
    def point(t,s):
        return [round(x+ux*t*L-uy*s,6),round(y+uy*t*L+ux*s,6)]
    def curve(a,b,c):
        return point(*a)+point(*b)+point(*c)
    start=point(0,-start_r)
    segments=[
        curve((.14,-start_r),(.32,-neck),(.46,-neck)),
        curve((.60,-neck),(.64,-r),(.78,-r)),
        curve((.91,-r),(1,-r*.62),(1,0)),
        curve((1,r*.62),(.91,r),(.78,r)),
        curve((.64,r),(.60,neck),(.46,neck)),
        curve((.32,neck),(.14,start_r),(0,start_r)),
    ]
    if start_r:
        segments.append(curve((0,start_r/3),(0,-start_r/3),(0,-start_r)))
    # A transverse gradient follows the actual flow orientation.
    lx,ly=recipe["light"]
    side=(lx*(-uy)+ly*ux)/math.hypot(lx,ly)
    peak=max(.18,min(.82,.5+.30*side))
    rgb=dl.rgb(recipe["color"])
    trans=recipe["translucency"]
    return {"id":recipe["layer_id"],"kind":"bezier","start":start,"segments":segments,
            "fill":recipe["color"],"visible":True,"opacity":round(1-.65*trans,6),
            "gradient":{"start":point(.78,-r),"end":point(.78,r),"stops":[
                {"offset":0,"color":tone(rgb,False,.40),"alpha":1-.35*trans},
                {"offset":peak,"color":tone(rgb,True,.55),"alpha":1},
                {"offset":1,"color":tone(rgb,False,.35),"alpha":1-.35*trans}]}}


def plan(scene,recipe):
    dl.validate(scene)
    layer=make_layer(recipe)
    layers=scene["layers"]
    source_id=recipe["source"]
    if source_id is None:
        dl.validate({**scene,"layers":[*layers,layer]})
        return [{"op":"add","layer":layer}]
    index=next((i for i,l in enumerate(layers) if l["id"]==source_id),None)
    if index is None:
        raise ValueError("drip attachment source missing")
    source=layers[index]
    if not source["visible"] or source["opacity"]==0 or source.get("clips"):
        raise ValueError("drip attachment requires visible unclipped source")
    outline=dl.outline(source)
    if not _contains(outline,recipe["attachment"]):
        raise ValueError("attachment must touch source silhouette")
    ux,uy=_basis(recipe)
    x,y=recipe["attachment"]
    # Require the bulb center to emerge from the source, not merely its tip.
    bulb=[x+ux*.78*recipe["length"],y+uy*.78*recipe["length"]]
    if _contains(outline,bulb):
        raise ValueError("drip bulb must extend beyond source silhouette")
    layer["clips"]=[{"id":source_id,"mode":"subtract"}]
    if source.get("group") is not None:
        layer["group"]=source["group"]
    final=layers[:index+1]+[layer]+layers[index+1:]
    dl.validate({**scene,"layers":final})
    return [{"op":"add","layer":layer},{"op":"move","id":layer["id"],"index":index+1}]
