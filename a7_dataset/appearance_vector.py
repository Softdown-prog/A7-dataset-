"""Restricted V0.6.8 appearance targets; geometry is supplied, not predicted."""
import math
import numpy as np
from .anatomy_vector import features as anatomy_features
from .anatomy_rig import forward_kinematics
from .character_appearance import STYLES,OUTFIT
from .materials import validate_material

SCHEMA="A7_APPEARANCE_VECTOR_V1"
ROLES=("torso","left_upper_arm","right_upper_arm")
MATERIALS=("fabric","metal")
ITEMS=("none","buckler","staff")
WARDROBE_FIELDS=("red","green","blue","specular","phase","frequency","strength")
ITEM_FIELDS=("rx","ry","depth","angle","red","green","blue","ambient","specular")
WARDROBE_BOUNDS=((0.,255.),)*3+((0.,1.),(0.,2*math.pi),(5.,9.),(.13,.24))
ITEM_BOUNDS=((.025,.85),)*3+((-math.pi,math.pi),)+((0.,255.),)*3+((0.,1.),)*2
BOUNDS=WARDROBE_BOUNDS*len(ROLES)+ITEM_BOUNDS
INPUT_WIDTH=5+len(STYLES)
OUTPUT_WIDTH=len(BOUNDS)
CATEGORICAL_WIDTH=len(ROLES)*len(MATERIALS)+len(ITEMS)
CIRCULAR=tuple(i%7==4 if i<21 else i==24 for i in range(OUTPUT_WIDTH))

def contract():
    return {"schema":SCHEMA,"roles":list(ROLES),"styles":list(STYLES),
            "materials":list(MATERIALS),"items":list(ITEMS),
            "wardrobe_fields":list(WARDROBE_FIELDS),"item_fields":list(ITEM_FIELDS),
            "bounds":[list(x) for x in BOUNDS],"input_width":INPUT_WIDTH,
            "output_width":OUTPUT_WIDTH,"categorical_width":CATEGORICAL_WIDTH,
            "attachment":"right_hand_center_offset_supplied_rig",
            "item_layer":"front","piece_count":"zero_or_one"}

def features(attrs):
    if not isinstance(attrs,dict) or set(attrs)!={"kind","category","canvas","view","style"} or attrs["style"] not in STYLES:
        raise ValueError("invalid appearance condition")
    return np.concatenate((anatomy_features({k:v for k,v in attrs.items() if k!="style"}),
                           np.asarray([attrs["style"]==s for s in STYLES],dtype=np.float32)))

def normalize(outfit,rig):
    forward_kinematics(rig)
    if (not isinstance(outfit,dict) or set(outfit)!={"schema","wardrobe","equipment"}
            or outfit["schema"]!=OUTFIT or set(outfit["wardrobe"])!=set(ROLES)):
        raise ValueError("invalid restricted outfit")
    values=[]
    materials=[]
    for role in ROLES:
        p=outfit["wardrobe"][role]
        if set(p)!={"color","specular","material"}:
            raise ValueError("invalid wardrobe patch")
        m=validate_material(p)
        materials.append(MATERIALS.index(m["name"]))
        values.extend([*p["color"],p["specular"],m["phase"],m["frequency"],m["strength"]])
    equipment=outfit["equipment"]
    item=0
    if not isinstance(equipment,list) or len(equipment)>1:
        raise ValueError("invalid equipment count")
    if equipment:
        e=equipment[0]
        contact=next(b["center_offset"] for b in rig["bones"] if b["id"]=="right_hand")
        if (set(e)!={"id","bone","layer","contact","minVisible","pieces"} or e["id"] not in ITEMS[1:]
                or e["bone"]!="right_hand" or e["layer"]!="front" or e["minVisible"]!=.1
                or e["contact"]!=contact or len(e["pieces"])!=1):
            raise ValueError("invalid item attachment")
        item=ITEMS.index(e["id"])
        p=e["pieces"][0]
        if (set(p)!={"formula","center","radii","depth","angle","color","ambient","specular"}
                or p["formula"]!=("capsule" if item==2 else "ellipsoid") or p["center"]!=contact):
            raise ValueError("invalid item primitive")
        values.extend([*p["radii"],p["depth"],p["angle"],*p["color"],p["ambient"],p["specular"]])
    else:
        values.extend([0.]*len(ITEM_FIELDS))
    if len(values)!=OUTPUT_WIDTH:
        raise ValueError("invalid numeric target length")
    mask=np.ones(OUTPUT_WIDTH,dtype=bool)
    if not item:
        mask[-len(ITEM_FIELDS):]=False
    result=[]
    for v,(lo,hi),active in zip(values,BOUNDS,mask):
        if active and (type(v) not in (float,int) or not math.isfinite(v) or not lo<=v<=hi):
            raise ValueError("appearance target outside bounds")
        result.append(2*(v-lo)/(hi-lo)-1 if active else 0.)
    return np.asarray(result,dtype=np.float32),np.asarray([*materials,item],dtype=np.int64),mask

def reconstruct(rig,values,categories):
    forward_kinematics(rig)
    v=np.asarray(values)
    c=np.asarray(categories)
    if (v.shape!=(OUTPUT_WIDTH,) or v.dtype.kind not in "fiu" or not np.isfinite(v).all()
            or np.any(np.abs(v)>1) or c.shape!=(len(ROLES)+1,) or c.dtype.kind not in "iu"
            or np.any(c[:-1]<0) or np.any(c[:-1]>=len(MATERIALS)) or not 0<=c[-1]<len(ITEMS)):
        raise ValueError("invalid appearance prediction")
    vals=[lo if x==-1 else hi if x==1 else lo+(float(x)+1)*(hi-lo)/2 for x,(lo,hi) in zip(v,BOUNDS)]
    wardrobe={}
    for i,role in enumerate(ROLES):
        r,g,b,spec,phase,freq,strength=vals[i*7:(i+1)*7]
        wardrobe[role]={"color":[r,g,b],"specular":spec,
                        "material":{"version":1,"name":MATERIALS[c[i]],"phase":phase,
                                    "frequency":freq,"strength":strength}}
    equipment=[]
    if c[-1]:
        rx,ry,depth,angle,r,g,b,ambient,spec=vals[-9:]
        contact=next(b["center_offset"] for b in rig["bones"] if b["id"]=="right_hand")[:]
        piece={"formula":"capsule" if c[-1]==2 else "ellipsoid","center":contact[:],
               "radii":[rx,ry],"depth":depth,"angle":angle,"color":[r,g,b],
               "ambient":ambient,"specular":spec}
        equipment=[{"id":ITEMS[c[-1]],"bone":"right_hand","layer":"front",
                    "contact":contact,"minVisible":.1,"pieces":[piece]}]
    return {"schema":OUTFIT,"wardrobe":wardrobe,"equipment":equipment}
