"""Planar articulated chains composed of named tapered tubes."""
import math
from . import drawing_lab as dl, drawing_sessions as ds, drawing_organic as organic

SCHEMA = "A7_ARTICULATED_CHAIN_V1"

def recipes(recipe):
    if not isinstance(recipe,dict) or set(recipe)!={"schema","prefix","joints","radii","fill","light","ambient"} or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid articulated chain")
    prefix=ds.checked_id(recipe["prefix"])
    joints=recipe["joints"]
    radii=recipe["radii"]
    if not isinstance(joints,list) or not 3<=len(joints)<=9 or not isinstance(radii,list) or len(radii)!=len(joints):
        raise ValueError("expected 3 to 9 joint positions and matching radii")
    joints=[dl.pair(j) for j in joints]
    result=[]
    for i,(a,b) in enumerate(zip(joints,joints[1:])):
        segment={"schema":organic.SCHEMA,"layer_id":ds.checked_id(f"{prefix}_segment_{i}"),
                 "start":a,"end":b,"radii":radii[i:i+2],"fill":recipe["fill"],
                 "light":recipe["light"],"ambient":recipe["ambient"]}
        organic.parameters(segment)
        result.append(segment)
    return result

def plan(scene,recipe):
    dl.validate(scene)
    layers=[{**organic.make_layer(r),"group":recipe["prefix"]} for r in recipes(recipe)]
    # Distinct editable parts share a joint center and radius. Later segments
    # paint above earlier ones; this is not a boolean union or skeletal rig.
    dl.validate({**scene,"layers":[*scene["layers"],*layers]})
    return [{"op":"add","layer":layer} for layer in layers]
