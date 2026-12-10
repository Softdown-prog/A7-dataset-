"""Original CPU organic height fields. Style-neutral, independently versioned.

Shapes and surface details are analytic and editable. No input photographs,
learned weights, project palette or polygon/mesh rendering.
"""
import math
import random
import numpy as np

SCHEMA="A7_ORGANIC_RECIPE_V1"
FAMILIES={"rock_round":"train","leaf_lance":"train",
          "leaf_round":"validation","rock_faceted":"test"}
FIELDS={"schema","family","size","rx","ry","depth","angle","phase",
        "irregularity","detail","color","accent","accent_coverage","light","ambient"}

def number(value,lo,hi,name):
    if type(value) not in (float,int) or not math.isfinite(value) or not lo<=value<=hi:
        raise ValueError("invalid organic "+name)

def validate(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid organic schema")
    family=recipe["family"]
    if not isinstance(family,str) or family not in FAMILIES:
        raise ValueError("unknown organic family")
    n=recipe["size"]
    if type(n) is not int or not 64<=n<=256:
        raise ValueError("organic canvas must be 64..256")
    for name,lo,hi in (("rx",.16,.62),("ry",.28,.68),("depth",.06,.5),
                       ("angle",-math.pi,math.pi),("phase",0,2*math.pi),
                       ("irregularity",0,.18),("detail",0,.35),
                       ("accent_coverage",0,1),("ambient",.15,.65)):
        number(recipe[name],lo,hi,name)
    for name in ("color","accent"):
        c=recipe[name]
        if not isinstance(c,list) or len(c)!=3:
            raise ValueError("invalid organic color")
        for v in c:
            number(v,0,255,name)
    light=recipe["light"]
    if not isinstance(light,list) or len(light)!=3:
        raise ValueError("invalid organic light")
    for v in light:
        number(v,-1,1,"light")
    if light[2]<=0 or abs(sum(v*v for v in light)-1)>1e-6:
        raise ValueError("expected unit light facing canvas")
    # Explicit silhouette bounds, not an automatic resize.
    if family.startswith("leaf") and recipe["rx"]>.42:
        raise ValueError("leaf width outside pilot domain")
    return recipe

def recipe_for(family,seed,size=96):
    if not isinstance(family,str) or family not in FAMILIES or type(seed) is not int:
        raise ValueError("invalid organic condition")
    r=random.Random(seed)
    leaf=family.startswith("leaf")
    base=r.choice(((80,131,60),(126,110,58),(55,122,110))) if leaf else r.choice(((123,129,136),(151,123,96),(113,112,127)))
    accent=[r.randint(45,105),r.randint(90,160),r.randint(35,90)] if not leaf else [min(255,v+35) for v in base]
    angle=r.uniform(-math.pi,math.pi)
    az=r.uniform(-math.pi,math.pi)
    elev=r.uniform(.65,1.1)
    result={"schema":SCHEMA,"family":family,"size":size,
            "rx":r.uniform(.20,.34) if leaf else r.uniform(.43,.59),
            "ry":r.uniform(.51,.66) if leaf else r.uniform(.36,.56),
            "depth":r.uniform(.07,.15) if leaf else r.uniform(.22,.42),
            "angle":angle,"phase":r.uniform(0,2*math.pi),
            "irregularity":r.uniform(.06,.16),"detail":r.uniform(.15,.3),
            "color":list(base),"accent":accent,
            "accent_coverage":r.uniform(.12,.55) if not leaf else r.uniform(.25,.65),
            "light":[math.cos(az)*math.cos(elev),math.sin(az)*math.cos(elev),math.sin(elev)],
            "ambient":r.uniform(.27,.42)}
    return validate(result)

def fields(recipe):
    """Height, silhouette, normals, material labels and unlit RGB albedo."""
    r=validate(recipe)
    n=r["size"]
    axis=(np.arange(n,dtype=np.float64)+.5)*2/n-1
    x,y=np.meshgrid(axis,axis)
    a=r["angle"]
    u=(x*math.cos(a)+y*math.sin(a))/r["rx"]
    v=(-x*math.sin(a)+y*math.cos(a))/r["ry"]
    p=r["phase"]
    ir=r["irregularity"]
    detail=r["detail"]
    # Multi-scale, band-limited analytic variation (not copied texture).
    noise=(np.sin(5.7*u+2.1*v+p)+.55*np.cos(11.3*u-8.1*v-p)
           +.25*np.sin(20.2*u+17.1*v+2*p))/1.8
    fine=(np.sin(26*u+21*v+p)*np.cos(18*u-25*v-p))
    if r["family"].startswith("rock"):
        theta=np.arctan2(v,u)
        boundary=1+ir*(.58*np.sin(3*theta+p)+.30*np.cos(5*theta-2*p)+.12*np.sin(7*theta+p))
        if r["family"]=="rock_faceted":
            sector=(theta+p+math.pi/6)%(math.pi/3)-math.pi/6
            boundary*=math.cos(math.pi/6)/np.cos(sector)
        q=np.hypot(u,v)/boundary
        mask=q<1
        dome=np.sqrt(np.maximum(0,1-q*q))
        # Fracture groove in local space; zero at silhouette.
        crack=np.exp(-((u+.24*np.sin(3*v+p)+.12*np.cos(5*v-p))/.035)**2)
        relief=dome*np.clip(1+detail*(.24*noise+.07*fine-.22*crack),.65,1.2)
        patch=.5+.5*np.clip(noise,-1,1)
        accent=mask&(patch>1-r["accent_coverage"])&(r["accent_coverage"]>0)
        texture=.55*noise+.23*fine-.25*crack
    else:
        t=np.clip((v+1)/2,0,1)
        exponent=.95 if r["family"]=="leaf_lance" else .53
        bend=ir*.35*np.sin(np.pi*t)*math.sin(p)
        width=np.sin(np.pi*t)**exponent*(1+ir*.35*np.sin(38*t+p))
        cross=(u-bend)/np.maximum(width,1e-9)
        mask=(np.abs(v)<1)&(np.abs(cross)<1)
        envelope=np.sqrt(np.maximum(0,1-cross*cross))*np.sin(np.pi*t)**.5
        midrib=np.exp(-((u-bend)/.055)**2)
        # Paired secondary veins follow the curved central axis.
        vein_phase=8.5*np.pi*(t-.12*np.abs(u-bend))+p
        secondary=np.exp(-18*np.sin(vein_phase)**2)*np.clip(1-np.abs(cross),0,1)
        relief=envelope*np.clip(.68+.24*midrib+.12*secondary+detail*.12*noise,.45,1.2)
        strength=np.maximum(midrib,.65*secondary)
        accent=mask&(strength>1-r["accent_coverage"])&(r["accent_coverage"]>0)
        texture=.45*noise+.12*fine+.18*secondary
    height=np.where(mask,np.clip(relief,0,1)*r["depth"],0.)
    if not mask.any() or mask[[0,-1],:].any() or mask[:,[0,-1]].any():
        raise ValueError("empty or clipped organic silhouette")
    dy,dx=np.gradient(height,2/n,2/n)
    normal=np.stack((-dx,-dy,np.ones_like(height)),axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    labels=np.where(mask,np.where(accent,2,1),0).astype(np.uint8)
    base=np.asarray(r["color"],dtype=float)
    highlight=np.asarray(r["accent"],dtype=float)
    albedo=np.where(accent[...,None],highlight,base)
    albedo=np.clip(albedo*(1+detail*texture[...,None]),0,255)
    albedo[~mask]=0
    return height,mask,normal,labels,albedo

def render(recipe):
    height,mask,normals,labels,albedo=fields(recipe)
    light=np.asarray(recipe["light"])
    diffuse=np.clip(normals@light,0,1)
    shade=recipe["ambient"]+(1-recipe["ambient"])*diffuse
    rgba=np.zeros((*mask.shape,4),dtype=np.uint8)
    rgba[mask,:3]=np.rint(np.clip(albedo*shade[...,None],0,255)).astype(np.uint8)[mask]
    rgba[mask,3]=255
    depth=np.rint(np.clip(height/recipe["depth"],0,1)*65535).astype(np.uint16)
    normal=np.zeros_like(rgba)
    normal[mask,:3]=np.rint(np.clip((normals[mask]+1)*127.5,0,255)).astype(np.uint8)
    normal[mask,3]=255
    return {"image":rgba,"mask":mask.astype(np.uint8)*255,"depth":depth,
            "normal":normal,"materials":labels,"albedo":np.rint(albedo).astype(np.uint8)}
