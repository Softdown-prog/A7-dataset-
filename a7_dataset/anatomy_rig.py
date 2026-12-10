"""2D local joint frames and forward kinematics; independent of raster contacts."""
import math
from .anatomy import PARENTS, assemble, condition
from .composition import vector, number

SCHEMA="A7_ANATOMY_RIG_V1"

def rotate(v,a):
    c,s=math.cos(a),math.sin(a)
    return [c*v[0]-s*v[1],s*v[0]+c*v[1]]

def add(a,b):
    return [x+y for x,y in zip(a,b)]

def sub(a,b):
    return [x-y for x,y in zip(a,b)]

def wrap(a):
    return (a+math.pi)%(2*math.pi)-math.pi

def extract_rig(recipe):
    assemble(recipe)
    frames={}
    bones=[]
    for part in recipe["parts"]:
        role,parent=part["id"],part["parent"]
        p=part["primitive"]
        angle=p["angle"]
        pivot=part["anchor"] if parent else p["center"]
        if parent:
            prev=frames[parent]
            offset=rotate(sub(pivot,prev["pivot"]),-prev["angle"])
            rotation=wrap(angle-prev["angle"])
        else:
            offset=list(pivot)
            rotation=angle
        bones.append({"id":role,"parent":parent,"joint_offset":offset,
                      "center_offset":rotate(sub(p["center"],pivot),-angle),
                      "rotation":rotation,"radii":[p["rx"],p["ry"]],
                      "depth":p["depth"]})
        frames[role]={"pivot":pivot,"angle":angle}
    return {"schema":SCHEMA,"condition":condition(recipe),"bones":bones}

def forward_kinematics(rig,deltas=None):
    if not isinstance(rig,dict) or set(rig)!={"schema","condition","bones"} or rig["schema"]!=SCHEMA:
        raise ValueError("invalid rig contract")
    attrs=rig["condition"]
    from .anatomy import FAMILIES
    if (not isinstance(attrs,dict) or set(attrs)!={"kind","category","canvas","view"}
            or attrs["kind"]!="anatomy" or attrs["category"] not in FAMILIES
            or attrs["view"]!="front" or type(attrs["canvas"]) is not int
            or not 64<=attrs["canvas"]<=256):
        raise ValueError("invalid rig condition")
    if deltas is None:
        deltas={}
    if (not isinstance(deltas,dict) or any(k not in PARENTS or not number(v,-math.pi,math.pi)
                                          for k,v in deltas.items())):
        raise ValueError("invalid joint rotations")
    bones=rig["bones"]
    if not isinstance(bones,list) or len(bones)!=len(PARENTS):
        raise ValueError("invalid bone count")
    frames={}
    for bone,(role,parent) in zip(bones,PARENTS.items()):
        if (not isinstance(bone,dict) or set(bone)!={"id","parent","joint_offset","center_offset","rotation","radii","depth"}
                or bone["id"]!=role or bone["parent"]!=parent
                or not vector(bone["joint_offset"],2,-2,2)
                or not vector(bone["center_offset"],2,-2,2)
                or not vector(bone["radii"],2,.025,.85)
                or not number(bone["depth"],.025,.85)
                or not number(bone["rotation"],-math.pi,math.pi)):
            raise ValueError("invalid bone")
        if parent:
            p=frames[parent]
            pivot=add(p["pivot"],rotate(bone["joint_offset"],p["angle"]))
            angle=wrap(p["angle"]+bone["rotation"]+deltas.get(role,0.))
        else:
            if bone["center_offset"]!=[0.,0.]:
                raise ValueError("root center must equal pivot")
            pivot=list(bone["joint_offset"])
            angle=wrap(bone["rotation"]+deltas.get(role,0.))
        frames[role]={"pivot":pivot,"angle":angle,
                      "center":add(pivot,rotate(bone["center_offset"],angle)),
                      "radii":list(bone["radii"]),"depth":bone["depth"]}
    return frames
