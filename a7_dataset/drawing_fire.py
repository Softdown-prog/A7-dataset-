"""Seeded stylized flame silhouette, clipped luminous core and optional embers."""
import math
import random

from . import drawing_lab as dl

SCHEMA = "A7_DRAWING_FIRE_V1"
FIELDS = {"schema","prefix","origin","rise","size","fuel","temperature",
          "turbulence","tongues","embers","seed"}


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid fire recipe")
    prefix=recipe["prefix"]
    if not isinstance(prefix,str) or not dl.ID.fullmatch(prefix) or len(prefix)>40:
        raise ValueError("invalid fire prefix")
    dl.pair(recipe["origin"])
    dx,dy=dl.pair(recipe["rise"])
    if math.hypot(dx,dy)<.001:
        raise ValueError("fire rise must be nonzero")
    w,h=dl.pair(recipe["size"])
    if not 8<=w<=192 or not 12<=h<=256:
        raise ValueError("invalid flame dimensions")
    for key in ("fuel","temperature","turbulence"):
        if not 0<=dl.number(recipe[key])<=1:
            raise ValueError("fire controls must be 0 to 1")
    for key,lo,hi in (("tongues",2,6),("embers",0,8)):
        if type(recipe[key]) is not int or not lo<=recipe[key]<=hi:
            raise ValueError("invalid "+key)
    if type(recipe["seed"]) is not int or not 0<=recipe["seed"]<2**32:
        raise ValueError("invalid fire seed")
    return recipe


def _mix(a,b,t):
    return "#"+"".join(f"{round(x+(y-x)*t):02x}" for x,y in zip(dl.rgb(a),dl.rgb(b)))


def _profile(heights,valleys):
    """Single outline, with ordered upper peaks and a rounded lower edge.

    The upper graph is strictly ordered along x. The lower arc remains below
    zero. A linear shear applied later preserves the simple contour.
    """
    n=len(heights)
    knots=[(-1,0)]
    for i,h in enumerate(heights):
        knots.append((-1+(2*i+1)/n,h))
        knots.append((-1+2*(i+1)/n,valleys[i] if i<n-1 else 0))
    upper=[]
    for i,(a,b) in enumerate(zip(knots,knots[1:])):
        # Two intermediate samples keep the contour smooth at valleys;
        # peaks themselves stay pointed. At most 37 upper vertices.
        for j in range(3):
            t=j/3
            k=t*t*(3-2*t) if i%2==0 else t
            upper.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*k))
    upper.append(knots[-1])
    lower=[(math.cos(i*math.pi/12),-.10*math.sin(i*math.pi/12))
           for i in range(1,12)]
    return upper+lower


def make_layers(recipe, *, phase=None, strength=0):
    parameters(recipe)
    if phase is not None and (type(phase) not in (int,float) or not math.isfinite(phase)
            or not 0<=phase<1 or type(strength) not in (int,float) or not 0<=strength<=1):
        raise ValueError("invalid fire motion")
    x,y=recipe["origin"]
    dx,dy=recipe["rise"]
    norm=math.hypot(dx,dy)
    ux,uy=dx/norm,dy/norm
    fuel,temp,turb=(recipe[k] for k in ("fuel","temperature","turbulence"))
    width,height=recipe["size"]
    W=width/2*(.65+.35*fuel)
    H=height*(.40+.60*fuel)
    rng=random.Random(recipe["seed"])
    count=recipe["tongues"]
    heights=[rng.uniform(.68,.90)+turb*rng.uniform(-.10,.10) for _ in range(count)]
    heights[count//2]=1
    valleys=[rng.uniform(.23,.43) for _ in range(count-1)]
    lean=turb*rng.uniform(-.5,.5)*W
    prefix=recipe["prefix"]
    body_id=prefix+"_body"

    def point(u,v):
        cross=W*u+lean*v
        if phase is not None:
            # Transverse travelling shear: root stays anchored, tip moves.
            cross+=strength*W*.32*max(v,0)**1.25*math.sin(math.tau*(phase-.8*v)+(recipe["seed"]%997)/997*math.tau)
        return [round(x+ux*H*v-uy*cross,6),round(y+uy*H*v+ux*cross,6)]

    outer=_mix("#a82b16","#e55e16",temp)
    mid=_mix("#e95b18","#ffae24",temp)
    hot=_mix("#ffbd42","#fff5ca",temp)
    core=_mix("#ffe073","#ffffff",temp)
    profile=_profile(heights,valleys)
    body={"id":body_id,"kind":"polygon","group":prefix,"visible":True,
          "fill":outer,"opacity":fuel,"points":[point(u,v) for u,v in profile],
          "gradient":{"start":point(0,-.10),"end":point(0,1),"stops":[
              {"offset":0,"color":mid,"alpha":.9},
              {"offset":.20,"color":hot,"alpha":1},
              {"offset":.52,"color":mid,"alpha":1},
              {"offset":.82,"color":outer,"alpha":.85},
              {"offset":1,"color":outer,"alpha":.45}]}}
    inner={"id":prefix+"_core","kind":"polygon","group":prefix,"visible":True,
           "fill":core,"opacity":round(fuel*.85,6),
           "points":[point(u*.48,v*.54) for u,v in profile],
           "clips":[{"id":body_id,"mode":"intersect"}],
           "gradient":{"start":point(0,-.054),"end":point(0,.54),"stops":[
               {"offset":0,"color":hot,"alpha":.8},
               {"offset":.28,"color":core,"alpha":1},
               {"offset":.65,"color":hot,"alpha":.6},
               {"offset":1,"color":mid,"alpha":0}]}}
    layers=[body,inner]
    for i in range(recipe["embers"]):
        u,v=rng.uniform(-.65,.65),rng.uniform(1.08,1.38)
        fade=1
        if phase is not None:
            age=(phase+i/max(1,recipe["embers"]))%1
            v=.88+.48*age
            fade=math.sin(math.pi*age)**2
        cx,cy=point(u,v)
        r=round(max(.6,min(3,width*.04))*rng.uniform(.6,1),6)
        layers.append({"id":f"{prefix}_ember_{i:02d}","kind":"ellipse","group":prefix,
                       "box":[round(cx-r,6),round(cy-r,6),2*r,2*r],
                       "fill":hot,"visible":True,"opacity":round(fuel*rng.uniform(.35,.8)*fade,6),
                       "gradient":{"center":[cx,cy],"radius":r,"stops":[
                           {"offset":0,"color":core,"alpha":1},
                           {"offset":.55,"color":hot,"alpha":.9},
                           {"offset":1,"color":mid,"alpha":0}]}})
    return layers


def plan(scene,recipe):
    dl.validate(scene)
    layers=make_layers(recipe)
    dl.validate({**scene,"layers":[*scene["layers"],*layers]})
    return [{"op":"add","layer":layer} for layer in layers]
