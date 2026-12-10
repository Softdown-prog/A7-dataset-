"""Fixed rig regression contract; no fitted vocabulary or target-derived inputs."""
import math
import numpy as np
from .anatomy import PARENTS, PROPORTIONS
from .anatomy_rig import SCHEMA as RIG_SCHEMA, forward_kinematics

SCHEMA="A7_ANATOMY_VECTOR_V1"
ROLES=tuple(PARENTS)
FIELDS=("joint_x","joint_y","center_x","center_y","rotation","rx","ry","depth")
BOUNDS=((-2.,2.),)*4+((-math.pi,math.pi),)+((.025,.85),)*3
INPUT_WIDTH=5
OUTPUT_WIDTH=len(ROLES)*len(FIELDS)

def contract():
    return {"schema":SCHEMA,"roles":list(ROLES),"parents":PARENTS,
            "fields":list(FIELDS),"bounds":[list(b) for b in BOUNDS],
            "features":["nominal_width","nominal_torso","nominal_legs","nominal_head","canvas"],
            "nominal_proportions":{k:list(v) for k,v in PROPORTIONS.items()},
            "input_width":INPUT_WIDTH,"output_width":OUTPUT_WIDTH,
            "root_center_inactive":True}

def features(attrs):
    if (not isinstance(attrs,dict) or set(attrs)!={"kind","category","canvas","view"}
            or attrs["kind"]!="anatomy" or attrs["category"] not in PROPORTIONS
            or attrs["view"]!="front" or type(attrs["canvas"]) is not int
            or not 64<=attrs["canvas"]<=256):
        raise ValueError("invalid anatomy condition")
    return np.asarray([*PROPORTIONS[attrs["category"]],(attrs["canvas"]-64)/192],dtype=np.float32)

def active_mask():
    mask=np.ones((len(ROLES),len(FIELDS)),dtype=bool)
    mask[0,2:4]=False
    return mask

def normalize(rig):
    forward_kinematics(rig)
    result=[]
    for bone in rig["bones"]:
        values=[*bone["joint_offset"],*bone["center_offset"],bone["rotation"],*bone["radii"],bone["depth"]]
        result.append([2*(v-lo)/(hi-lo)-1 for v,(lo,hi) in zip(values,BOUNDS)])
    return np.asarray(result,dtype=np.float64)

def reconstruct(attrs,values):
    features(attrs)
    v=np.asarray(values)
    if (v.shape!=(len(ROLES),len(FIELDS)) or v.dtype.kind not in "fiu"
            or not np.isfinite(v).all() or np.any(np.abs(v)>1)
            or np.any(v[~active_mask()]!=0)):
        raise ValueError("invalid rig vector")
    bones=[]
    for (role,parent),row in zip(PARENTS.items(),v):
        x,y,cx,cy,angle,rx,ry,depth=[lo if a==-1 else hi if a==1 else lo+(float(a)+1)*(hi-lo)/2 for a,(lo,hi) in zip(row,BOUNDS)]
        bones.append({"id":role,"parent":parent,"joint_offset":[x,y],"center_offset":[cx,cy],
                      "rotation":angle,"radii":[rx,ry],"depth":depth})
    rig={"schema":RIG_SCHEMA,"condition":attrs,"bones":bones}
    forward_kinematics(rig)
    return rig

def compare_rigs(predicted,target):
    if predicted["condition"]!=target["condition"]:
        raise ValueError("different rig conditions")
    p,t=forward_kinematics(predicted),forward_kinematics(target)
    scale=target["condition"]["canvas"]/2
    mean=lambda values:float(np.mean(list(values)))
    children=ROLES[1:]
    return {"joint_error_px":mean(math.dist(p[k]["pivot"],t[k]["pivot"])*scale for k in children),
            "center_error_px":mean(math.dist(p[k]["center"],t[k]["center"])*scale for k in ROLES),
            "angle_error_deg":mean(abs(math.degrees(math.atan2(math.sin(p[k]["angle"]-t[k]["angle"]),math.cos(p[k]["angle"]-t[k]["angle"])))) for k in ROLES),
            "radii_mae_px":mean(abs(a-b)*scale for k in ROLES for a,b in zip(p[k]["radii"],t[k]["radii"])),
            "bone_length_error_px":mean(abs(math.dist(p[k]["pivot"],p[PARENTS[k]]["pivot"])-math.dist(t[k]["pivot"],t[PARENTS[k]]["pivot"]))*scale for k in children)}
