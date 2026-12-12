"""Deterministic CPU material preview and orthographic shadow map."""
import math

from .volume_geometry import cross, normalize, subtract
from .volume_stone import surface, tint
from .volume_relief import FIELDS as RELIEF_FIELDS, validate_relief, perturb


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def scalar(value, low, high, name):
    if type(value) not in (int,float) or not math.isfinite(value) or not low<=value<=high:
        raise ValueError("Invalid "+name)
    return value


def settings(recipe):
    profiles=recipe.get("materialProfiles",{})
    if set(profiles)-set(recipe["materials"]):
        raise ValueError("Unknown material profile")
    for name,p in profiles.items():
        if set(p)-{"roughness","metallic","emission","texture","frequency","contrast","saturation","rimStrength","rimPower","shadowAmbient","toneSteps","mossCoverage","mossColor"}-RELIEF_FIELDS:
            raise ValueError("Unsupported material field")
        validate_relief(p)
        for key,default,lo,hi in (("roughness",.8,0,1),("metallic",0,0,1),("emission",0,0,1),
                                  ("frequency",12,.1,100),("contrast",0,0,.5),("saturation",1,0,2),
                                  ("rimStrength",0,0,1),("rimPower",3,1,8),("shadowAmbient",0,0,1)):
            scalar(p.get(key,default),lo,hi,key)
        if "toneSteps" in p and (type(p["toneSteps"]) is not int or not 2<=p["toneSteps"]<=16):
            raise ValueError("Invalid toneSteps")
        if p.get("texture","plain") not in ("plain","grain","weave","marble","stone"):
            raise ValueError("Unknown texture")
        if "mossCoverage" in p or "mossColor" in p:
            if p.get("texture")!="stone" or not {"mossCoverage","mossColor"}<=p.keys():
                raise ValueError("Moss requires stone texture, coverage and color")
            scalar(p["mossCoverage"],0,1,"mossCoverage")
            c=p["mossColor"]
            if not isinstance(c,list) or len(c)!=3 or any(type(v) is not int or not 0<=v<=255 for v in c):
                raise ValueError("Invalid mossColor")
    light=recipe.get("lighting",{})
    if set(light)-{"direction","ambient","diffuse","specular","shadows"}:
        raise ValueError("Unsupported lighting field")
    direction=light.get("direction",[-.45,-.55,.70])
    if not isinstance(direction,list) or len(direction)!=3:
        raise ValueError("Invalid light direction")
    direction=normalize(tuple(scalar(v,-1,1,"light direction") for v in direction))
    if type(light.get("shadows",False)) is not bool:
        raise ValueError("Invalid shadows flag")
    return (profiles,direction,scalar(light.get("ambient",.35),0,1,"ambient"),
            scalar(light.get("diffuse",.65),0,1,"diffuse"),
            scalar(light.get("specular",.3),0,1,"specular"),light.get("shadows",False))


def base_color(rgb, saturation=1):
    """Scale RGB chroma around weighted luma, limited to the RGB gamut.

    Identity at 1; neutral grays remain neutral. This is an artistic
    sRGB-space adjustment, not a physically based color transform.
    """
    if saturation == 1:
        return tuple(rgb)
    luma = .2126*rgb[0] + .7152*rgb[1] + .0722*rgb[2]
    delta = tuple(value-luma for value in rgb)
    factor = saturation
    for d in delta:
        if d > 0:
            factor = min(factor, (255-luma)/d)
        elif d < 0:
            factor = min(factor, -luma/d)
    return tuple(max(0, min(255, luma+factor*d)) for d in delta)


def surface_attributes(rgb,profile,point,n):
    """Intrinsic pigment, shading normal and texture modulation, before light."""
    if profile.get("reliefStrength",0):
        n=perturb(point,n,profile)
    f=profile.get("frequency",12)
    x,y,z=(v*f for v in point)
    pattern=profile.get("texture","plain")
    if pattern=="grain":
        noise=math.sin(x*1.7+math.sin(z*2.1))*math.cos(y*2.3+z)
    elif pattern=="weave":
        noise=math.sin(x)*math.sin(z)+.35*math.cos(y*2)
    elif pattern=="marble":
        noise=math.sin(x+y+2*math.sin(z*.8))
    elif pattern=="stone":
        noise,moss=surface(point,n,f,profile.get("mossCoverage",0))
        if moss:
            rgb=tint(rgb,profile["mossColor"],moss)
    else:
        noise=0
    modulation=1+profile.get("contrast",0)*noise
    return rgb,n,modulation


def shade(rgb,profile,point,n,light,view,ambient,diffuse,specular,visibility):
    return shade_attributes(surface_attributes(rgb,profile,point,n),profile,light,view,ambient,diffuse,specular,visibility)


def shade_attributes(attributes,profile,light,view,ambient,diffuse,specular,visibility):
    """Use the same intrinsic sample for beauty and optional render passes."""
    rgb,n,modulation=attributes
    ndl=max(0,dot(n,light))
    rough=profile.get("roughness",.8)
    metal=profile.get("metallic",0)
    emission=profile.get("emission",0)
    half=tuple(a+b for a,b in zip(light,view))
    hlen=math.sqrt(dot(half,half))
    highlight=max(0,dot(n,half)/hlen)**(4+124*(1-rough)**2) if hlen>1e-8 and ndl>0 else 0
    base=ambient+visibility*diffuse*ndl*(1-.35*metal)
    # Opt-in stylization. Direct shadow visibility is only a cavity proxy,
    # not ambient occlusion; emission and specular remain separate.
    shadow_ambient=profile.get("shadowAmbient",0)
    if shadow_ambient:
        base-=ambient*shadow_ambient*(1-visibility)
    steps=profile.get("toneSteps")
    if steps is not None:
        base=round(max(0,min(1,base))*(steps-1))/(steps-1)
    rim_strength=profile.get("rimStrength",0)
    rim=0
    if rim_strength:
        facing=max(0,min(1,dot(n,view)))
        rim=rim_strength*(1-facing)**profile.get("rimPower",3)
    result=[]
    for value in rgb:
        color=value/255
        reflected=specular*visibility*highlight*(.04*(1-metal)+color*metal)
        result.append(round(255*max(0,min(1,color*(modulation*base+emission+rim)+reflected))))
    return tuple(result)+(255,)


def samples(a,b,c,size):
    den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
    if abs(den)<1e-10:
        return
    for y in range(max(0,math.floor(min(a[1],b[1],c[1]))),min(size,math.ceil(max(a[1],b[1],c[1]))+1)):
        for x in range(max(0,math.floor(min(a[0],b[0],c[0]))),min(size,math.ceil(max(a[0],b[0],c[0]))+1)):
            u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den
            v=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den
            w=1-u-v
            if min(u,v,w)>=-1e-8:
                yield x,y,u,v,w


class ShadowMap:
    def __init__(self, triangles, light, size=192):
        self.size=size
        self.light=light
        axis=min(((1,0,0),(0,1,0),(0,0,1)),key=lambda a:abs(dot(a,light)))
        self.right=normalize(cross(axis,light))
        self.up=cross(light,self.right)
        coords=[(dot(p,self.right),dot(p,self.up)) for _,_,vs in triangles for p in vs]
        xmin,xmax=min(p[0] for p in coords),max(p[0] for p in coords)
        ymin,ymax=min(p[1] for p in coords),max(p[1] for p in coords)
        self.center=((xmin+xmax)/2,(ymin+ymax)/2)
        self.scale=(size-4)/max(xmax-xmin,ymax-ymin,.001)
        self.depth=[-math.inf]*(size*size)
        for _,_,verts in triangles:
            a,b,c=map(self.project,verts)
            for x,y,u,v,w in samples(a,b,c,size):
                i=y*size+x
                self.depth[i]=max(self.depth[i],u*a[2]+v*b[2]+w*c[2])

    def project(self,p):
        return ((dot(p,self.right)-self.center[0])*self.scale+self.size/2,
                (dot(p,self.up)-self.center[1])*self.scale+self.size/2,dot(p,self.light))

    def visibility(self,p,n):
        x,y,z=self.project(p)
        bias=(1.1+1.5*(1-max(0,dot(n,self.light))))/self.scale
        lit=0
        for dy in (0,1):
            for dx in (0,1):
                ix,iy=math.floor(x-.5)+dx,math.floor(y-.5)+dy
                lit+=not (0<=ix<self.size and 0<=iy<self.size and self.depth[iy*self.size+ix]>z+bias)
        return .25+.75*lit/4
