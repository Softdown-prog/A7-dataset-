"""Structured composition targets, with independent categorical and numerical channels."""
import math
import numpy as np

from .commands import encode, decode
from .geometry import EXTENDED_SPLITS, OBJECT_SPLITS
from .materials import MATERIALS
from .structures import VARIANTS
from .supervised import condition

SCHEMA = "A7_OBJECT_GRAPH_V1"
# Fixed vocabulary; not fitted on held-out examples. No template lookup in decoder.
ROLES = ("blade", "guard", "grip", "pommel", "rim", "face", "boss", "trunk",
         "crown", "left", "right", "walls", "roof", "door", "window_left",
         "window_right", "body", "lid", "lock", "shaft", "window")
SHAPES = (*EXTENDED_SPLITS, "blade", "roof")
MATERIAL_NAMES = tuple(MATERIALS)
MAX_PARTS = 16  # existing object recipe schema, not a training resource limit
FIELDS = ("center_x", "center_y", "rx", "ry", "depth", "angle",
          "red", "green", "blue", "ambient", "specular", "phase", "frequency", "strength")
BOUNDS = ((-.9,.9),)*2 + ((.025,.85),)*3 + ((-math.pi,math.pi),) + ((0.,255.),)*3 + ((0.,1.),)*2 + ((0.,2*math.pi),(5.,9.),(.13,.24))
LIGHT_BOUNDS = ((-math.pi,math.pi),(0.,math.pi/2))
HEADS = {"role": len(ROLES), "parent": MAX_PARTS, "shape": len(SHAPES), "material": len(MATERIAL_NAMES)}
INPUT_WIDTH = len(OBJECT_SPLITS) + len(VARIANTS) + len(MATERIAL_NAMES) + 1

def contract():
    return {"schema": SCHEMA, "roles": list(ROLES), "shapes": list(SHAPES),
            "materials": list(MATERIAL_NAMES), "categories": list(OBJECT_SPLITS),
            "variants": list(VARIANTS), "max_parts": MAX_PARTS,
            "fields": list(FIELDS), "bounds": [list(b) for b in BOUNDS],
            "light_bounds": [list(b) for b in LIGHT_BOUNDS],
            "contact_fields": ["pixel_x","pixel_y"], "range": [-1,1],
            "parent_encoding": "zero_root_otherwise_one_based_preceding_slot"}

def validate_attrs(attrs):
    if (not isinstance(attrs,dict) or set(attrs) != {"kind","category","canvas","variant","materials"}
            or attrs["kind"] != "composition" or attrs["category"] not in OBJECT_SPLITS
            or type(attrs["canvas"]) is not int or not 64 <= attrs["canvas"] <= 256
            or attrs["variant"] not in VARIANTS or not isinstance(attrs["materials"],list)
            or not attrs["materials"] or any(m not in MATERIAL_NAMES for m in attrs["materials"])
            or sorted(set(attrs["materials"])) != attrs["materials"]):
        raise ValueError("invalid V2 object condition")

def features(attrs):
    validate_attrs(attrs)
    return np.asarray([float(attrs["category"] == c) for c in OBJECT_SPLITS]
                      + [float(attrs["variant"] == v) for v in VARIANTS]
                      + [float(m in attrs["materials"]) for m in MATERIAL_NAMES]
                      + [(attrs["canvas"]-64)/192], dtype=np.float32)

def scale(values, bounds):
    return [2*(v-lo)/(hi-lo)-1 for v,(lo,hi) in zip(values,bounds)]

def unscale(values, bounds):
    if not isinstance(values,(list,tuple)) or len(values)!=len(bounds):
        raise ValueError("invalid numeric vector shape")
    output = []
    for v,(lo,hi) in zip(values,bounds):
        if type(v) not in (int,float) or not math.isfinite(v) or not -1 <= v <= 1:
            raise ValueError("invalid normalized value")
        output.append(lo if v == -1 else hi if v == 1 else lo+(v+1)*(hi-lo)/2)
    return output

def normalize_object(recipe):
    recipe = decode(encode(recipe))
    if recipe.get("version") != 2:
        raise ValueError("V2 composition required")
    attrs = condition(recipe)["attributes"]
    validate_attrs(attrs)
    x,y,z = recipe["light"]
    light = scale([math.atan2(y,x), math.atan2(z,math.hypot(x,y))], LIGHT_BOUNDS)
    contacts = {s["child"]: s["pixel"] for s in recipe["sockets"]}
    slots = []
    ids = {}
    for i,part in enumerate(recipe["parts"],1):
        p = part["primitive"]
        m = p["material"]
        values = [*p["center"], p["rx"],p["ry"],p["depth"],p["angle"],*p["color"],
                  p["ambient"],p["specular"],m["phase"],m["frequency"],m["strength"]]
        slot = {"role":ROLES.index(part["id"]), "parent":ids[part["parent"]] if part["parent"] else 0,
                "shape":SHAPES.index(p["formula"]), "material":MATERIAL_NAMES.index(m["name"]),
                "values":scale(values,BOUNDS),
                "contact":scale(contacts[part["id"]], ((0,recipe["size"]-1),)*2) if i>1 else [0.,0.]}
        slots.append(slot)
        ids[part["id"]] = i
    return {"schema":SCHEMA,"light":light,"parts":slots}

def reconstruct_object(attrs,target):
    validate_attrs(attrs)
    if (not isinstance(target,dict) or set(target)!={"schema","light","parts"} or target["schema"]!=SCHEMA
            or not isinstance(target["parts"],list) or not 2<=len(target["parts"])<=MAX_PARTS):
        raise ValueError("invalid object graph")
    az,el=unscale(target["light"],LIGHT_BOUNDS)
    if el<=0:
        raise ValueError("light must face visible hemisphere")
    light=[math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el)]
    size=attrs["canvas"]
    recipe={"formula":attrs["category"],"version":2,"size":size,"depth":1.,
            "light":light,"variant":attrs["variant"],"parts":[],"sockets":[]}
    for i,slot in enumerate(target["parts"]):
        if not isinstance(slot,dict) or set(slot)!=set(HEADS)|{"values","contact"}:
            raise ValueError("invalid part slot")
        for name,n in HEADS.items():
            if type(slot[name]) is not int or not 0<=slot[name]<n:
                raise ValueError("invalid categorical field: "+name)
        parent=slot["parent"]
        if (i==0 and parent!=0) or (i>0 and not 1<=parent<=i):
            raise ValueError("invalid parent index")
        role=ROLES[slot["role"]]
        if any(p["id"]==role for p in recipe["parts"]):
            raise ValueError("duplicate part role")
        parent_name=recipe["parts"][parent-1]["id"] if parent else None
        cx,cy,rx,ry,depth,angle,r,g,b,ambient,specular,phase,freq,strength=unscale(slot["values"],BOUNDS)
        p={"formula":SHAPES[slot["shape"]],"size":size,"center":[cx,cy],
           "rx":rx,"ry":ry,"depth":depth,"angle":angle,"color":[r,g,b],"light":light,
           "ambient":ambient,"specular":specular,
           "material":{"version":1,"name":MATERIAL_NAMES[slot["material"]],
                       "phase":phase,"frequency":freq,"strength":strength}}
        pixel=unscale(slot["contact"],((0,size-1),)*2)
        if not i and slot["contact"] != [0.,0.]:
            raise ValueError("root contact must be inactive")
        recipe["parts"].append({"id":role,"parent":parent_name,"primitive":p})
        if i:
            # Discrete raster coordinate quantization only; never search for a substitute contact.
            recipe["sockets"].append({"parent":parent_name,"child":role,
                                      "pixel":[round(v) for v in pixel]})
    recipe=decode(encode(recipe))
    if condition(recipe)["attributes"]!=attrs:
        raise ValueError("prediction violates requested materials")
    return recipe
