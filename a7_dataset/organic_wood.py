"""Versioned 2D analytic wood relief; no project-specific style or meshes."""
import math
import random
import numpy as np
from .organic import number

SCHEMA="A7_ORGANIC_WOOD_RECIPE_V1"
FAMILIES={"branch_curved":"train","stump_radial":"train","log_cut":"validation","root_fork":"test"}
KEYS={"schema","family","size","seed","angle","width","length","depth","bend",
      "detail","branches","bark","cut","light","ambient"}

def validate(r):
    if not isinstance(r,dict) or set(r)!=KEYS or r["schema"]!=SCHEMA:
        raise ValueError("invalid wood recipe")
    if not isinstance(r["family"],str) or r["family"] not in FAMILIES:
        raise ValueError("invalid wood family")
    if type(r["size"]) is not int or not 64<=r["size"]<=256 or type(r["seed"]) is not int:
        raise ValueError("invalid wood canvas or seed")
    if type(r["branches"]) is not int or not 3<=r["branches"]<=7:
        raise ValueError("invalid branch count")
    for key,lo,hi in (("angle",-math.pi,math.pi),("width",.10,.22),("length",.48,.68),
                      ("depth",.12,.42),("bend",-.18,.18),("detail",0,.65),("ambient",.2,.6)):
        number(r[key],lo,hi,key)
    for key in ("bark","cut","light"):
        if not isinstance(r[key],list) or len(r[key])!=3:
            raise ValueError("invalid wood vector")
        for v in r[key]:
            number(v,-1 if key=="light" else 0,1 if key=="light" else 255,key)
    if r["light"][2]<=0 or abs(sum(v*v for v in r["light"])-1)>1e-6:
        raise ValueError("invalid unit light")
    return r

def recipe_for(family,seed,size=96):
    if family not in FAMILIES or type(seed) is not int:
        raise ValueError("invalid wood condition")
    g=random.Random(seed)
    az=g.uniform(-math.pi,math.pi)
    el=g.uniform(.65,1.1)
    bark=g.choice(([104,77,52],[132,105,79],[84,82,76],[109,84,73]))
    cut=[min(255,c+d) for c,d in zip(bark,(54,43,26))]
    return validate({"schema":SCHEMA,"family":family,"size":size,"seed":seed,
        "angle":g.uniform(-math.pi,math.pi),"width":g.uniform(.13,.20),
        "length":g.uniform(.50,.66),"depth":g.uniform(.20,.36),
        "bend":g.uniform(-.15,.15),"detail":g.uniform(.36,.60),"branches":g.randint(3,7),
        "bark":bark,"cut":cut,"light":[math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el)],
        "ambient":g.uniform(.28,.42)})

def render(r):
    return _render(r, refined=False)

def _render(r, refined=False):
    r=validate(r)
    n=r["size"]; axis=(np.arange(n,dtype=np.float64)+.5)*2/n-1
    x,y=np.meshgrid(axis,axis)
    a=r["angle"]; u=x*math.cos(a)+y*math.sin(a); v=-x*math.sin(a)+y*math.cos(a)
    g=random.Random(r["seed"]); phase=g.uniform(0,2*math.pi)
    width,length,detail=r["width"],r["length"],r["detail"]
    height=np.zeros_like(x); tone=np.zeros_like(x); labels=np.zeros_like(x,dtype=np.uint8)
    def merge(h,t,mask,label):
        visible=mask & ((h>height)|(labels==0))
        if refined and label==1:
            # Smooth unions only where two bark supports already overlap.
            # No extension into empty canvas and no blending into cut wood.
            joint=mask&(labels==1)
            width=.095
            diff=np.abs(h-height)
            mix=np.clip(.5+(h-height)/(2*width),0,1)
            fused=np.maximum(height,h)+np.maximum(width-diff,0)**2/(4*width)
            tone[joint]=(tone*(1-mix)+t*mix)[joint]
            height[joint]=fused[joint]
            visible &= ~joint
        height[visible]=h[visible]; tone[visible]=t[visible]; labels[visible]=label
    def sweep(start,end,control,r0,r1,lift):
        # A curved tapered centerline, evaluated by nearest points on short
        # analytic curve intervals; the cross-section is rounded, not polygonal.
        pts=[]
        for k in range(17):
            t=k/16; s=1-t
            pts.append((s*s*start[0]+2*s*t*control[0]+t*t*end[0],
                        s*s*start[1]+2*s*t*control[1]+t*t*end[1]))
        best=np.full_like(x,np.inf); across=np.zeros_like(x); along=np.zeros_like(x)
        for i,(p,q) in enumerate(zip(pts,pts[1:])):
            dx,dy=q[0]-p[0],q[1]-p[1]; norm=dx*dx+dy*dy
            if norm<=1e-12:
                continue
            t=np.clip(((u-p[0])*dx+(v-p[1])*dy)/norm,0,1)
            tt=(i+t)/16; radius=r0+(r1-r0)*tt
            if refined:
                radius*=1+.075*np.sin(11*tt+phase)*(1-tt)
                radius=np.maximum(radius,.45/n)
            ox,oy=u-p[0]-t*dx,v-p[1]-t*dy
            d=np.hypot(ox,oy)/radius
            better=d<best
            best=np.minimum(best,d)
            across=np.where(better,(-ox*dy+oy*dx)/math.sqrt(norm)/radius,across)
            along=np.where(better,tt,along)
        support=best<1
        groove=np.sin(19*across+2.1*np.sin(8*along+phase)+phase)
        fine=np.sin(47*across+10*along+phase)*np.cos(23*along-2*phase)
        ridge=(.55*groove+.24*fine+.21*np.sin(9*across-6*along))
        if refined:
            # Warped ridges and broken grain instead of uniform parallel stripes.
            warp=across+.10*np.sin(8*along+phase)+.045*np.sin(23*along-phase)
            groove=np.sin(17*warp+1.5*np.sin(5*along+phase))
            fine=np.sin(35*warp+8*along)*np.cos(19*along+phase)*min(1,n/128)
            knot=np.exp(-((along-.33)/.12)**2)*np.sin(12*np.hypot(warp-.15,(along-.33)*3))
            ridge=.48*groove+.22*fine+.20*np.sin(8*warp-4*along)+.10*knot
        dome=np.sqrt(np.maximum(0,1-best*best))
        h=lift*dome*np.clip(1+detail*.16*ridge,.72,1.2)
        merge(h,.65*ridge+.25*fine,support,1)
    def disk(cx,cy,rx,ry,lift):
        sx,sy=(u-cx)/rx,(v-cy)/ry
        q=np.hypot(sx,sy); theta=np.arctan2(sy,sx)
        border=1+.035*np.sin(5*theta+phase)
        support=q<border
        ring=np.sin(34*q+1.0*np.sin(3*theta+phase)*q+.45*np.sin(17*q))
        if refined:
            ring=np.sin(35*q+1.65*np.sin(3*theta+phase)*q+.72*np.sin(12*q+.4*np.cos(theta)))
            ring=.78*ring+.22*np.sin(63*q+2*q*np.cos(theta+phase))*min(1,n/128)
        fissure=np.exp(-70*np.sin(3*theta+phase+.6*q)**2)*np.clip((q-.48)*2,0,1)
        h=lift*(.85+.10*np.sqrt(np.maximum(0,1-(q/border)**2))-.025*detail*fissure)
        merge(h,.60*ring-.35*fissure,support,2)
    f=r["family"]; bend=r["bend"]
    if f=="stump_radial":
        # Connected roots radiate from the base before raised cut surface.
        for k in range(r["branches"]):
            theta=2*math.pi*k/r["branches"]+g.uniform(-.16,.16)
            reach=length*g.uniform(.78,1)
            ex,ey=reach*math.cos(theta),reach*math.sin(theta)
            if refined:
                # Broader irregular buttresses taper naturally into roots.
                taper=.17+.05*math.sin(theta+phase)
                sweep((.10*ex,.08+.10*ey),(ex,ey),
                      (.48*ex-(bend+.10*math.sin(theta+phase))*ey,
                       .48*ey+(bend+.10*math.sin(theta+phase))*ex),
                      width*(.87+.09*math.cos(theta+phase)),width*taper,.48)
            else:
                sweep((0,.08),(ex,ey),(.40*ex-bend*ey,.40*ey+bend*ex),width*.73,width*.15,.40)
        if refined:
            sweep((0,.10),(0,-.09),(bend*.25,-.01),width*1.42,width*1.24,.78)
            disk(0,-.09,width*1.13,width*.91,.95)
        else:
            sweep((0,.12),(0,-.15),(bend*.25,-.02),width*1.42,width*1.30,.78)
            disk(0,-.15,width*1.18,width*.84,.95)
    elif f=="log_cut":
        sweep((0,-length*.70),(0,length*.70),(bend,0),width,width*.92,.75)
        disk(0,length*.70,width*.82,width*.52,.86)
    else:
        sweep((0,length*.80),(bend,-length*.77),(bend*.70,.02),width,width*.28,.86)
        for k in range(r["branches"]):
            t=(k+1)/(r["branches"]+1); side=(-1)**k
            sy=length*(.65-1.22*t); sx=bend*(1-t)
            ex=side*length*g.uniform(.38,.80); ey=sy-length*g.uniform(.16,.36)
            if f=="root_fork":
                ey=sy+length*g.uniform(.08,.26)
            sweep((sx,sy),(ex,ey),(sx+ex*.38,sy+(ey-sy)*.30),
                  width*(.55-.22*t),width*.10,.48-.10*t)
    mask=labels>0
    if not mask.any() or mask[[0,-1],:].any() or mask[:,[0,-1]].any():
        raise ValueError("empty or clipped wood silhouette")
    height=np.clip(height,0,1)*r["depth"]
    dy,dx=np.gradient(height,2/n,2/n)
    normals=np.stack((-dx,-dy,np.ones_like(height)),axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    base=np.where((labels==2)[...,None],np.asarray(r["cut"]),np.asarray(r["bark"]))
    albedo=np.clip(base*(1+detail*.30*tone[...,None]),0,255)
    albedo[~mask]=0
    shade=r["ambient"]+(1-r["ambient"])*np.clip(normals@np.asarray(r["light"]),0,1)
    if refined:
        from .organic_finish import contact_factor
        shade*=contact_factor(height,labels,r["depth"])
    rgba=np.zeros((*mask.shape,4),dtype=np.uint8)
    rgba[mask,:3]=np.rint(np.clip(albedo*shade[...,None],0,255)).astype(np.uint8)[mask]; rgba[mask,3]=255
    normal=np.zeros_like(rgba)
    normal[mask,:3]=np.rint((normals[mask]+1)*127.5).astype(np.uint8); normal[mask,3]=255
    return {"image":rgba,"mask":mask.astype(np.uint8)*255,
            "depth":np.rint(height/r["depth"]*65535).astype(np.uint16),
            "normal":normal,"materials":labels,"albedo":np.rint(albedo).astype(np.uint8)}
