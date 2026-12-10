"""Original weathered rock relief and continuous secondary material coverage."""
import math
import random
import numpy as np
from .organic import number

SCHEMA = "A7_ORGANIC_ROCK_RECIPE_V1"
FAMILIES = {"weathered_oval": "train", "moss_cluster": "train",
            "stratified_rock": "validation", "fractured_mass": "test"}
KEYS = {"schema","family","size","seed","rx","ry","angle","depth","irregularity",
        "roughness","moss_coverage","moss_relief","edge_softness","stone","moss",
        "light","ambient"}

def validate(r):
    if not isinstance(r,dict) or set(r)!=KEYS or r["schema"]!=SCHEMA:
        raise ValueError("invalid rock recipe")
    if not isinstance(r["family"],str) or r["family"] not in FAMILIES:
        raise ValueError("invalid rock family")
    if type(r["size"]) is not int or not 64<=r["size"]<=256 or type(r["seed"]) is not int:
        raise ValueError("invalid rock size or seed")
    for k,lo,hi in (("rx",.32,.65),("ry",.28,.60),("angle",-math.pi,math.pi),
                    ("depth",.12,.48),("irregularity",0,.22),("roughness",0,.65),
                    ("moss_coverage",0,1),("moss_relief",0,.06),
                    ("edge_softness",.02,.20),("ambient",.20,.65)):
        number(r[k],lo,hi,k)
    for k in ("stone","moss","light"):
        if not isinstance(r[k],list) or len(r[k])!=3:
            raise ValueError("invalid rock vector")
        for v in r[k]:
            number(v,-1 if k=="light" else 0,1 if k=="light" else 255,k)
    if r["light"][2]<=0 or abs(sum(v*v for v in r["light"])-1)>1e-6:
        raise ValueError("invalid light")
    return r

def recipe_for(family,seed,size=96):
    if not isinstance(family,str) or family not in FAMILIES or type(seed) is not int:
        raise ValueError("invalid rock condition")
    g=random.Random(seed)
    az=g.uniform(-math.pi,math.pi); el=g.uniform(.65,1.15)
    return validate({"schema":SCHEMA,"family":family,"size":size,"seed":seed,
        "rx":g.uniform(.45,.60),"ry":g.uniform(.34,.53),"angle":g.uniform(-math.pi,math.pi),
        "depth":g.uniform(.23,.40),"irregularity":g.uniform(.12,.20),
        "roughness":g.uniform(.30,.58),"moss_coverage":g.uniform(.18,.65),
        "moss_relief":g.uniform(.012,.04),"edge_softness":g.uniform(.06,.13),
        "stone":g.choice([[113,121,128],[142,119,98],[106,102,116]]),
        "moss":g.choice([[69,112,46],[106,126,62],[56,113,91]]),
        "light":[math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el)],
        "ambient":g.uniform(.30,.45)})

def smooth(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)

def noise(u,v,frequency,g):
    # Bounded smooth value noise in local coordinates. Grid is generated once
    # per octave; wrapping avoids dependence on image resolution or crop.
    grid=np.array([g.uniform(-1,1) for _ in range(64*64)]).reshape(64,64)
    x,y=u*frequency,v*frequency
    ix,iy=np.floor(x).astype(int),np.floor(y).astype(int)
    tx,ty=smooth(x-ix),smooth(y-iy)
    a=grid[iy%64,ix%64]*(1-tx)+grid[iy%64,(ix+1)%64]*tx
    b=grid[(iy+1)%64,ix%64]*(1-tx)+grid[(iy+1)%64,(ix+1)%64]*tx
    return a*(1-ty)+b*ty

def fields(recipe):
    r=validate(recipe); n=r["size"]
    axis=(np.arange(n,dtype=np.float64)+.5)*2/n-1
    x,y=np.meshgrid(axis,axis)
    a=r["angle"]; u=(x*math.cos(a)+y*math.sin(a))/r["rx"]
    v=(-x*math.sin(a)+y*math.cos(a))/r["ry"]
    g=random.Random(r["seed"]); p=g.uniform(0,2*math.pi)
    theta=np.arctan2(v,u)
    boundary=1+r["irregularity"]*(.50*np.sin(3*theta+p)+.32*np.cos(5*theta-2*p)+.18*np.sin(9*theta+p))
    q=np.hypot(u,v)/boundary
    mask=q<1
    if not mask.any() or mask[[0,-1],:].any() or mask[:,[0,-1]].any():
        raise ValueError("empty or clipped rock")
    low=noise(u,v,2.5,g); mid=noise(u,v,6,g); grain=noise(u,v,15,g)
    # Highest frequencies are attenuated at low resolutions, reducing aliasing.
    fine=noise(u,v,28,g)*min(1.,n/128)
    f=r["family"]
    if f=="stratified_rock":
        lines=np.sin(13*(v+.14*u)+1.2*low+p)
        fracture=np.exp(-10*lines*lines)*.55
    elif f=="fractured_mass":
        fracture=np.maximum(np.exp(-((u+.25*v+.14*low)/.055)**2),
                            .7*np.exp(-((v-.30*u+.12*mid)/.045)**2))
    else:
        fracture=np.exp(-((u+.22*np.sin(3*v+p)+.10*low)/.055)**2)*.65
    dome=np.sqrt(np.maximum(0,1-q*q))
    rough=r["roughness"]
    stone_h=dome*np.clip(.83+rough*(.19*low+.12*mid+.045*grain-.13*fracture),.48,.98)
    # Distinct macro patches and fine breakup, not a hard color threshold.
    patch=(.57*low+.29*mid+.10*grain+.04*fine if f!="moss_cluster"
           else .38*low+.40*mid+.17*grain+.05*fine)
    coverage=r["moss_coverage"]
    if coverage==0:
        blend=np.zeros_like(x)
    elif coverage==1:
        blend=mask.astype(float)
    else:
        threshold=float(np.quantile(patch[mask],1-coverage))
        blend=smooth(.5+(patch-threshold)/(2*r["edge_softness"]))*mask
    # Blend is a material weight, not a semantic segmentation of external art.
    height=np.where(mask,np.clip(stone_h+r["moss_relief"]*blend*dome*(.75+.25*grain),0,1)*r["depth"],0.)
    dy,dx=np.gradient(height,2/n,2/n)
    normals=np.stack((-dx,-dy,np.ones_like(height)),axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    stone=np.asarray(r["stone"])*(1+rough*(.21*mid+.14*grain+.10*fine-.22*fracture)[...,None])
    moss=np.asarray(r["moss"])*(1+(.18*mid+.19*grain+.11*fine)[...,None])
    albedo=np.clip(stone*(1-blend[...,None])+moss*blend[...,None],0,255)
    albedo[~mask]=0
    labels=np.where(mask,np.where(blend>=.5,2,1),0).astype(np.uint8)
    return height,mask,normals,labels,albedo,blend

def render(recipe):
    height,mask,normals,labels,albedo,blend=fields(recipe)
    shade=recipe["ambient"]+(1-recipe["ambient"])*np.clip(normals@np.asarray(recipe["light"]),0,1)
    rgba=np.zeros((*mask.shape,4),dtype=np.uint8)
    rgba[mask,:3]=np.rint(albedo*shade[...,None]).astype(np.uint8)[mask]
    rgba[mask,3]=255
    normal=np.zeros_like(rgba)
    normal[mask,:3]=np.rint(np.clip((normals[mask]+1)*127.5,0,255)).astype(np.uint8)
    normal[mask,3]=255
    return {"image":rgba,"mask":mask.astype(np.uint8)*255,
            "depth":np.rint(height/recipe["depth"]*65535).astype(np.uint16),
            "normal":normal,"materials":labels,"albedo":np.rint(albedo).astype(np.uint8),
            "blend":np.rint(blend*255).astype(np.uint8)}
