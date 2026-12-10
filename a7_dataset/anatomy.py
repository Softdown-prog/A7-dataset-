"""Original front-view humanoid supervision, separate from object recipes."""
import math
import random
import numpy as np

from .commands import validate_primitive
from .composition import number, vector
from .materials import apply_material
from .render import fields, render

SCHEMA = "A7_ANATOMY_RECIPE_V1"
FAMILIES = {"balanced":"train", "slender":"train", "sturdy":"train",
            "compact":"validation", "long_limbed":"test"}
# Width, torso height, leg length, head scale; not anatomical measurements.
PROPORTIONS = {"balanced":(1.,1.,1.,1.), "slender":(.82,1.04,1.05,.93),
               "sturdy":(1.18,1.,.94,1.02), "compact":(1.06,.87,.80,1.12),
               "long_limbed":(.90,.93,1.16,.88)}
PARENTS = {"torso":None,"pelvis":"torso","neck":"torso","head":"neck"}
for side in ("left","right"):
    PARENTS.update({side+"_upper_arm":"torso",side+"_forearm":side+"_upper_arm",
                    side+"_hand":side+"_forearm",side+"_thigh":"pelvis",
                    side+"_shin":side+"_thigh",side+"_foot":side+"_shin"})

def _pixel(anchor,size):
    return [round((v+1)*size/2-.5) for v in anchor]

def _contact(anchor,parent_mask,child_mask):
    shared=parent_mask & child_mask
    if not shared.any():
        raise ValueError("disconnected anatomy joint")
    x,y=_pixel(anchor,shared.shape[0])
    ys,xs=np.nonzero(shared)
    d=(xs-x)**2+(ys-y)**2
    i=int(d.argmin())
    if d[i]>9:
        raise ValueError("joint too far from projected anchor")
    return [int(xs[i]),int(ys[i])]

def _proposal(family,rng,size):
    width,torso,legs,head=PROPORTIONS[family]
    width*=rng.uniform(.94,1.06)
    torso*=rng.uniform(.96,1.04)
    legs*=rng.uniform(.96,1.04)
    head*=rng.uniform(.94,1.06)
    # Common global scale leaves a transparent margin even for long limbs.
    scale=rng.uniform(.84,.94)
    az=rng.uniform(-2.7,-.5)
    el=rng.uniform(.70,1.10)
    light=[math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el)]
    skin=rng.choice(((211,158,115),(160,106,76),(110,73,56),(237,192,151)))
    cloth=[rng.randint(55,175) for _ in range(3)]
    trousers=[rng.randint(45,125) for _ in range(3)]
    boots=[rng.randint(45,85) for _ in range(3)]
    parts=[]
    def point(x,y):
        return [x*scale,y*scale]
    def add(role,center,rx,ry,depth,anchor,color,material=None,shape="ellipsoid",angle=0.):
        p={"formula":shape,"size":size,"center":point(*center),"rx":rx*scale,
           "ry":ry*scale,"depth":depth,"angle":angle,"color":list(color),
           "light":light,"ambient":.34,"specular":.08}
        if material:
            p=apply_material(p,material,rng.getrandbits(64))
            p["color"]=list(color)
        parts.append({"id":role,"parent":PARENTS[role],"anchor":point(*anchor) if anchor else None,
                      "primitive":p})
    def segment(role,start,end,radius,depth,color,material):
        dx,dy=end[0]-start[0],end[1]-start[1]
        add(role,((start[0]+end[0])/2,(start[1]+end[1])/2),
            radius,math.hypot(dx,dy)/2+radius*.85,depth,start,color,material,
            "capsule",math.atan2(-dx,dy))
    hip_y=.10
    shoulder_y=-.29*torso
    neck_y=-.40*torso
    head_y=neck_y-.19*head
    add("torso",(0,-.15*torso),.245*width,.29*torso,.17,None,cloth,"fabric")
    add("pelvis",(0,.075),.205*width,.15,.13,(0,.035),trousers,"fabric")
    add("neck",(0,neck_y),.085*width,.12,.095,(0,neck_y+.06),skin,shape="capsule")
    add("head",(0,head_y),.145*head,.18*head,.14,(0,neck_y-.065),skin)
    for side,sign in (("left",-1),("right",1)):
        shoulder=(sign*.18*width,shoulder_y)
        elbow=(sign*(.31*width+rng.uniform(.015,.045)),.005)
        wrist=(sign*(.37*width+rng.uniform(.015,.045)),.24)
        segment(side+"_upper_arm",shoulder,elbow,.086*width,.105,cloth,"fabric")
        segment(side+"_forearm",elbow,wrist,.068*width,.085,skin,None)
        add(side+"_hand",(wrist[0]+sign*.012,wrist[1]+.052),.065*width,.094,.075,
            wrist,skin)
        hip=(sign*.106*width,hip_y)
        knee=(sign*(.135*width+rng.uniform(-.012,.012)),hip_y+.30*legs)
        ankle=(sign*(.16*width+rng.uniform(-.012,.012)),hip_y+.59*legs)
        segment(side+"_thigh",hip,knee,.092*width,.12,trousers,"fabric")
        segment(side+"_shin",knee,ankle,.071*width,.09,trousers,"fabric")
        add(side+"_foot",(ankle[0]+sign*.025,ankle[1]+.060),.091*width,.095,.075,
            ankle,boots,"leather",shape="capsule")
    # Preserve a fixed, declared traversal independent of generation loops.
    by_id={p["id"]:p for p in parts}
    parts=[by_id[k] for k in PARENTS]
    masks={p["id"]:fields(p["primitive"])[1] for p in parts}
    joints=[{"parent":p["parent"],"child":p["id"],"pixel":_contact(
             p["anchor"],masks[p["parent"]],masks[p["id"]])} for p in parts if p["parent"]]
    return {"schema":SCHEMA,"family":family,"size":size,"view":"front",
            "light":light,"parts":parts,"joints":joints}

def generate_recipe(family,seed,size):
    if family not in FAMILIES or type(seed) is not int or type(size) is not int or not 64<=size<=256:
        raise ValueError("invalid anatomy generation request")
    rng=random.Random(seed)
    for _ in range(32):
        try:
            recipe=_proposal(family,rng,size)
            assemble(recipe)
            return recipe
        except ValueError:
            continue
    raise ValueError("no valid anatomy proposal")

def condition(recipe):
    return {"kind":"anatomy","category":recipe["family"],"canvas":recipe["size"],"view":"front"}

def assemble(recipe,shaded=False):
    if (not isinstance(recipe,dict) or set(recipe)!={"schema","family","size","view","light","parts","joints"}
            or recipe["schema"]!=SCHEMA or recipe["family"] not in FAMILIES or recipe["view"]!="front"
            or type(recipe["size"]) is not int or not 64<=recipe["size"]<=256
            or not vector(recipe["light"],3,-1,1) or recipe["light"][2]<=0
            or abs(sum(v*v for v in recipe["light"])-1)>1e-6):
        raise ValueError("invalid anatomy recipe")
    parts=recipe["parts"]
    if not isinstance(parts,list) or len(parts)!=len(PARENTS):
        raise ValueError("invalid anatomy part count")
    n=recipe["size"]
    height=np.zeros((n,n),dtype=np.float64)
    normal=np.zeros((n,n,3),dtype=np.float64)
    labels=np.zeros((n,n),dtype=np.uint8)
    rgba=np.zeros((n,n,4),dtype=np.uint8) if shaded else None
    masks={}
    anchors={}
    for i,(part,(role,parent)) in enumerate(zip(parts,PARENTS.items()),1):
        if (not isinstance(part,dict) or set(part)!={"id","parent","anchor","primitive"}
                or part["id"]!=role or part["parent"]!=parent):
            raise ValueError("invalid anatomy hierarchy")
        anchor=part["anchor"]
        if (parent is None and anchor is not None) or (parent is not None and not vector(anchor,2,-.9,.9)):
            raise ValueError("invalid joint anchor")
        p=part["primitive"]
        if (not isinstance(p,dict) or not vector(p.get("center"),2,-.9,.9)
                or p.get("size")!=n or p.get("light")!=recipe["light"]
                or p.get("formula") not in ("ellipsoid","capsule")):
            raise ValueError("invalid anatomy primitive")
        validate_primitive({k:v for k,v in p.items() if k!="center"})
        h,mask,norm=fields(p)
        if mask[[0,-1],:].any() or mask[:,[0,-1]].any():
            raise ValueError("clipped anatomy part")
        if parent and not (mask&masks[parent]).any():
            raise ValueError("disconnected anatomy part")
        masks[role]=mask
        anchors[role]=anchor
        height[mask]=h[mask]
        normal[mask]=norm[mask]
        labels[mask]=i
        if shaded:
            _,image=render(p)
            rgba[mask]=image[mask]
    if any(not np.any(labels==i) for i in range(1,len(parts)+1)):
        raise ValueError("fully occluded anatomy part")
    joints=recipe["joints"]
    if not isinstance(joints,list) or len(joints)!=len(parts)-1:
        raise ValueError("invalid joint count")
    for joint,(role,parent) in zip(joints,list(PARENTS.items())[1:]):
        if (not isinstance(joint,dict) or set(joint)!={"parent","child","pixel"}
                or joint["parent"]!=parent or joint["child"]!=role
                or not isinstance(joint["pixel"],list) or len(joint["pixel"])!=2
                or any(type(v) is not int or not 0<=v<n for v in joint["pixel"])):
            raise ValueError("invalid anatomy joint")
        x,y=joint["pixel"]
        ax,ay=_pixel(anchors[role],n)
        if not (masks[parent][y,x] and masks[role][y,x]) or (x-ax)**2+(y-ay)**2>9:
            raise ValueError("anatomy joint outside contact")
    return height,labels>0,normal,labels,rgba
