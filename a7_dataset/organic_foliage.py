"""Original hierarchical foliage in 2D height fields, independent of game style."""
import math
import random
import numpy as np
from .organic import number

SCHEMA="A7_ORGANIC_FOLIAGE_RECIPE_V1"
FAMILIES={"rosette_cluster":"train","rounded_shrub":"train","fern_fronds":"validation","branching_sapling":"test"}
KEYS={"schema","family","size","seed","angle","spread","leaf_width","leaf_length",
      "depth","branches","leaves_per_branch","detail","stem","leaf","vein","light","ambient"}

def validate(r):
    if not isinstance(r,dict) or set(r)!=KEYS or r["schema"]!=SCHEMA:
        raise ValueError("invalid foliage recipe")
    if not isinstance(r["family"],str) or r["family"] not in FAMILIES:
        raise ValueError("invalid foliage family")
    for k,lo,hi in (("size",64,256),("branches",4,9),("leaves_per_branch",3,7)):
        if type(r[k]) is not int or not lo<=r[k]<=hi:
            raise ValueError("invalid foliage "+k)
    if type(r["seed"]) is not int:
        raise ValueError("invalid foliage seed")
    for k,lo,hi in (("angle",-math.pi,math.pi),("spread",.40,.62),("leaf_width",.035,.095),
                    ("leaf_length",.09,.20),("depth",.10,.36),("detail",0,.65),("ambient",.2,.6)):
        number(r[k],lo,hi,k)
    for k in ("stem","leaf","vein","light"):
        if not isinstance(r[k],list) or len(r[k])!=3:
            raise ValueError("invalid foliage vector")
        for v in r[k]:
            number(v,-1 if k=="light" else 0,1 if k=="light" else 255,k)
    if r["light"][2]<=0 or abs(sum(v*v for v in r["light"])-1)>1e-6:
        raise ValueError("invalid foliage light")
    return r

def recipe_for(family,seed,size=96):
    if not isinstance(family,str) or family not in FAMILIES or type(seed) is not int:
        raise ValueError("invalid foliage condition")
    g=random.Random(seed)
    az=g.uniform(-math.pi,math.pi); el=g.uniform(.65,1.1)
    leaf=g.choice(([67,122,58],[115,143,67],[88,122,102],[141,107,58]))
    return validate({"schema":SCHEMA,"family":family,"size":size,"seed":seed,
        "angle":g.uniform(-math.pi,math.pi),"spread":g.uniform(.46,.60),
        "leaf_width":g.uniform(.052,.083),"leaf_length":g.uniform(.12,.18),
        "depth":g.uniform(.16,.30),"branches":g.randint(5,8),"leaves_per_branch":g.randint(4,6),
        "detail":g.uniform(.35,.60),"stem":[93,79,50],"leaf":leaf,
        "vein":[min(255,v+25) for v in leaf],
        "light":[math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el)],"ambient":g.uniform(.29,.44)})

def hierarchy(recipe):
    """Explicit stable parent IDs, leaf roots on stems, independent from raster colors."""
    return _hierarchy(recipe, refined=False)

def _hierarchy(recipe, refined=False):
    r=validate(recipe)
    g=random.Random(r["seed"]); f=r["family"]; s=r["spread"]; a=r["angle"]
    root=(0.,0.) if f!="branching_sapling" else (0.,.25)
    nodes=[{"id":0,"parent":None,"kind":"root","point":list(root)}]
    def rotate(p):
        return [p[0]*math.cos(a)-p[1]*math.sin(a),p[0]*math.sin(a)+p[1]*math.cos(a)]
    nodes[0]["point"]=rotate(root)
    for k in range(r["branches"]):
        theta=2*math.pi*k/r["branches"]+g.uniform(-.13,.13)
        if f=="branching_sapling":
            theta=-math.pi+(k+.5)*math.pi/r["branches"]
        reach=s*g.uniform(.77,.98)
        dx,dy=math.cos(theta),math.sin(theta)
        end=(root[0]+reach*dx,root[1]+reach*dy)
        bid=len(nodes)
        node={"id":bid,"parent":0,"kind":"stem","start":rotate(root),"end":rotate(end),
              "radius":.016 if f=="fern_fronds" else .023,"z":.08+.06*k/r["branches"]}
        if refined:
            curve=.14*reach*math.sin(theta*2+.73*k)
            control=(root[0]+.5*reach*dx-curve*dy,root[1]+.5*reach*dy+curve*dx)
            node["control"]=rotate(control)
            node["radius"]*=1.28
        nodes.append(node)
        for j in range(r["leaves_per_branch"]):
            t=.18+.74*(j+1)/r["leaves_per_branch"]
            p=(root[0]+(end[0]-root[0])*t,root[1]+(end[1]-root[1])*t)
            side=(-1)**j
            tilt=side*(.88 if f=="fern_fronds" else .55)+g.uniform(-.17,.17)
            if f=="rosette_cluster": tilt*=.6
            if refined:
                # Leaf bases follow the actual curved stem, including tangent.
                p=((1-t)**2*root[0]+2*(1-t)*t*control[0]+t*t*end[0],
                   (1-t)**2*root[1]+2*(1-t)*t*control[1]+t*t*end[1])
                tangent=math.atan2((1-t)*(control[1]-root[1])+t*(end[1]-control[1]),
                                   (1-t)*(control[0]-root[0])+t*(end[0]-control[0]))
                tilt=side*(.96 if f=="fern_fronds" else .82)+g.uniform(-.16,.16)
            else:
                tangent=theta
            scale=(1-.45*t) if f=="fern_fronds" else g.uniform(.83,1.12)
            length=r["leaf_length"]*scale
            width=r["leaf_width"]*scale*(1.12 if f=="rounded_shrub" else .72 if f=="fern_fronds" else 1)
            if refined and f in ("rounded_shrub","rosette_cluster"):
                # Denser overlapping broad leaves, strongest nearer the root.
                width*=1.20+.16*(1-t)
                length*=1.04+.10*(1-t)
            node={"id":len(nodes),"parent":bid,"kind":"leaf","base":rotate(p),
                  "angle":tangent+tilt+a,"length":length,"width":width,
                  "z":.16+.13*(1-t)+g.uniform(0,.055),"phase":g.uniform(0,2*math.pi),
                  "tone":g.uniform(-.13,.13)}
            if refined:
                node["curl"]=g.uniform(-.23,.23)
            nodes.append(node)
    return nodes

def render(r):
    return _render(r, refined=False)

def _render(r, refined=False):
    r=validate(r); n=r["size"]; axis=(np.arange(n,dtype=np.float64)+.5)*2/n-1
    x,y=np.meshgrid(axis,axis); height=np.zeros_like(x); tone=np.zeros_like(x)
    labels=np.zeros_like(x,dtype=np.uint8); parts=np.zeros_like(labels)
    # Height winner is deterministic, and separate part IDs retain visible ownership.
    def merge(h,mask,material,value,pid):
        visible=mask&((labels==0)|(h>height))
        height[visible]=h[visible]; labels[visible]=material[visible]
        tone[visible]=value[visible]; parts[visible]=pid
    for node in _hierarchy(r, refined)[1:]:
        if node["kind"]=="stem":
            sx,sy=node["start"]; ex,ey=node["end"]; dx,dy=ex-sx,ey-sy
            t=np.clip(((x-sx)*dx+(y-sy)*dy)/(dx*dx+dy*dy),0,1)
            radius=node["radius"]*(1-.57*t)
            q=np.hypot(x-sx-t*dx,y-sy-t*dy)/radius
            if refined:
                # Distance to short intervals of the explicit quadratic stem.
                cx,cy=node["control"]
                points=[((1-j/12)**2*sx+2*(1-j/12)*(j/12)*cx+(j/12)**2*ex,
                         (1-j/12)**2*sy+2*(1-j/12)*(j/12)*cy+(j/12)**2*ey)
                         for j in range(13)]
                q=np.full_like(x,np.inf)
                t=np.zeros_like(x)
                for j,(p0,p1) in enumerate(zip(points,points[1:])):
                    ddx,ddy=p1[0]-p0[0],p1[1]-p0[1]
                    s=np.clip(((x-p0[0])*ddx+(y-p0[1])*ddy)/(ddx*ddx+ddy*ddy),0,1)
                    pos=(j+s)/12
                    rad=np.maximum(node["radius"]*(1-.50*pos),1.35/n)
                    dist=np.hypot(x-p0[0]-s*ddx,y-p0[1]-s*ddy)/rad
                    t=np.where(dist<q,pos,t); q=np.minimum(q,dist)
            mask=q<1
            h=node["z"]+.09*np.sqrt(np.maximum(0,1-q*q))
            merge(h,mask,np.ones_like(labels),.14*np.sin(19*t),node["id"])
        else:
            bx,by=node["base"]; a=node["angle"]; dx,dy=math.cos(a),math.sin(a)
            t=((x-bx)*dx+(y-by)*dy)/node["length"]
            u=(-(x-bx)*dy+(y-by)*dx)/node["width"]
            tc=np.clip(t,0,1); phase=node["phase"]
            width=np.sin(np.pi*tc)**(.58 if r["family"]=="rounded_shrub" else .84)
            width*=1+.10*r["detail"]*np.sin(26*tc+phase)
            if refined:
                u=u-node["curl"]*np.sin(np.pi*tc)
                width*=1+.10*r["detail"]*np.sin(39*tc-phase)
                width+=.16*(1-tc)
            cross=u/np.maximum(width,1e-9)
            mask=(t>0)&(t<1)&(np.abs(cross)<1)
            if refined:
                petiole=(t>=-.05)&(t<=.20)&(np.abs(u)<max(.12,1.10/(n*node["width"])))
                mask|=petiole
            dome=np.sqrt(np.maximum(0,1-cross*cross))*np.sin(np.pi*tc)**.5
            rib=np.exp(-(u/.10)**2)
            secondary=np.exp(-12*np.sin(5*np.pi*(tc-.18*np.abs(u))+phase)**2)*np.maximum(0,1-np.abs(cross))
            h=node["z"]+.22*dome*(.78+.17*rib+.05*secondary)
            detail=np.sin(15*tc+9*u+phase)*np.cos(12*u-4*tc)
            material=np.where((rib>.55)|(secondary>.68),3,2).astype(np.uint8)
            if refined:
                # Broader veins taper; variation follows lamina, not screen axes.
                detail=.60*detail+.40*np.sin(33*tc-12*u+phase)*np.sin(19*u+phase)*min(1,n/128)
                h+=.025*dome*np.sin(2*np.pi*tc+phase)
                material=np.where(petiole,1,material).astype(np.uint8)
            merge(h,mask,material,node["tone"]+.09*r["detail"]*detail+.06*secondary,node["id"])
    mask=labels>0
    if not mask.any() or mask[[0,-1],:].any() or mask[:,[0,-1]].any():
        raise ValueError("empty or clipped foliage silhouette")
    height=np.where(mask,np.clip(height,0,1)*r["depth"],0.)
    dy,dx=np.gradient(height,2/n,2/n)
    normals=np.stack((-dx,-dy,np.ones_like(height)),axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    if refined:
        from .organic_finish import local_normals
        normals=local_normals(height,parts,2/n)
    palette=np.asarray([[0,0,0],r["stem"],r["leaf"],r["vein"]],dtype=float)
    albedo=np.clip(palette[labels]*(1+tone[...,None]),0,255); albedo[~mask]=0
    shade=r["ambient"]+(1-r["ambient"])*np.clip(normals@np.asarray(r["light"]),0,1)
    if refined:
        from .organic_finish import contact_factor
        shade*=contact_factor(height,parts,r["depth"])
    rgba=np.zeros((*mask.shape,4),dtype=np.uint8)
    rgba[mask,:3]=np.rint(albedo*shade[...,None]).astype(np.uint8)[mask]; rgba[mask,3]=255
    normal=np.zeros_like(rgba); normal[mask,:3]=np.rint(np.clip((normals[mask]+1)*127.5,0,255)).astype(np.uint8)
    normal[mask,3]=255
    return {"image":rgba,"mask":mask.astype(np.uint8)*255,"depth":np.rint(height/r["depth"]*65535).astype(np.uint16),
            "normal":normal,"materials":labels,"albedo":np.rint(albedo).astype(np.uint8),"parts":parts}
