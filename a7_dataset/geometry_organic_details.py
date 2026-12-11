"""Paired V3 organic detail candidates: attached head forms and leaf clusters."""
import argparse
import copy
import json
import math
import random
from .foundation_geometry import canonical,digest,require,FLAGS
from .geometry_contours import add,direction,cubic,program,K
from .geometry_vegetation import leaf
from . import geometry_organic_refinement as v2

SCHEMA="A7_ORGANIC_DETAIL_REFINEMENT_V3"
FAMILIES=v2.FAMILIES

def ellipse(center,axis,major,minor):
    """Affine image of four cubic circle quarters; contains its inscribed diamond."""
    require(len(center)==len(axis)==2 and all(math.isfinite(x) for x in (*center,*axis,major,minor))
            and major>0 and minor>0 and math.isclose(math.hypot(*axis),1,abs_tol=1e-9),
            "invalid ellipse")
    n=[-axis[1],axis[0]]
    def point(x,y):
        return add(add(center,axis,x*major),n,y*minor)
    p=[(1,0),(0,1),(-1,0),(0,-1)]
    commands=[{"op":"moveTo","args":point(*p[0])}]
    for i,(x,y) in enumerate(p):
        u,v=p[(i+1)%4]
        commands.append(cubic(point(x+K*u,y+K*v),point(u+K*x,v+K*y),point(u,v)))
    commands.append({"op":"closePath","args":[]})
    return program(commands)

def rotate(t,angle):
    c,s=math.cos(angle),math.sin(angle)
    return [c*t[0]-s*t[1],s*t[0]+c*t[1]]

def head_parts(anchor,axis,r,scale,aspect,sign,name):
    """Head and muzzle overlap by construction; eye is an interior overlay.

    Relative to the head ellipse, the eye control hull is inside the
    inscribed diamond |x/major|+|y/minor|<1, independently of orientation.
    """
    w=r*scale
    major=aspect*w;minor=1.2*w
    n=[-axis[1],axis[0]]
    eye=add(add(anchor,axis,.26*major),n,sign*.24*minor)
    eye_r=.13*w
    require(.26+.24+eye_r/major+eye_r/minor<1,"eye exceeds head interior")
    muzzle=add(anchor,axis,.72*major)
    return [
        {"id":"head:"+name,"kind":"head","parent":"joint:"+name,
         "anchor_xy":anchor,"center_xy":anchor,"program":ellipse(anchor,axis,major,minor)},
        {"id":"muzzle:"+name,"kind":"muzzle","parent":"head:"+name,
         "anchor_xy":muzzle,"center_xy":muzzle,"program":ellipse(muzzle,axis,.8*w,.65*w)},
        {"id":"eye:"+name,"kind":"eye","parent":"head:"+name,
         "anchor_xy":eye,"center_xy":eye,"program":ellipse(eye,axis,eye_r,eye_r)},
    ]

def monster_details(family,geometry,params):
    s=geometry["skeleton"];parents={b["id"]:b["parent"] for b in s["bones"]}
    names=("neck_left_3","neck_center_3","neck_right_3") if family=="hydra" else ("head",)
    out={}
    for field,positions in (("rest_parts",s["rest_joints_xy"]),("posed_parts",s["posed_joints_xy"])):
        parts=[]
        for name in names:
            p=positions[name];t,_=direction(positions[parents[name]],p)
            parts.extend(head_parts(p,t,geometry["joint_radii"][name],params["detail_scale"],
                                    params["head_aspect"],params["eye_side"],name))
        out[field]=parts
    return out

def vegetation_details(family,geometry,params):
    nodes={n["id"]:n["xy"] for n in geometry["nodes"]}
    parts=[]
    for base in geometry["parts"]:
        if base["kind"]!="leaf":
            continue
        name=base["node_ids"][0];p=nodes[name]
        t=base["axis"];length=base["length"]*params["detail_scale"]
        if family=="willow":
            # Downward fan, with narrower blades than broadleaf.
            t=[0.,1.]
            angles=(-params["fan_angle"],0.,params["fan_angle"])
            factors=(.9,1.25,.9);width_factor=.7
        else:
            angles=(-params["fan_angle"],params["fan_angle"])
            factors=(1.,.85);width_factor=1.
        for i,(angle,factor) in enumerate(zip(angles,factors)):
            axis=rotate(t,angle)
            L=length*factor;W=base["control_width"]*params["detail_scale"]*width_factor
            parts.append({"id":f"foliage:{name}:{i}","kind":"cluster_leaf",
                          "parent":"joint:"+name,"anchor_xy":p,"axis":axis,
                          "length":L,"control_width":W,"program":leaf(p,axis,L,W)})
    return {"parts":parts}

def decorate(domain,geometry_v2,params):
    require(domain in FAMILIES and geometry_v2.get("schema")==v2.SCHEMA
            and geometry_v2.get("domain")==domain
            and geometry_v2.get("family") in FAMILIES[domain],"invalid V2 geometry")
    family=geometry_v2["family"]
    require(isinstance(params,dict),"invalid parameters")
    def num(k,a,b):
        x=params[k]
        return type(x) in (int,float) and math.isfinite(x) and a<=x<=b
    if domain=="monster":
        require(set(params)=={"detail_scale","head_aspect","eye_side"}
                and num("detail_scale",.3,1.2) and num("head_aspect",1.5,2.0)
                and type(params["eye_side"]) is int and params["eye_side"] in (-1,1),"invalid head parameters")
        details=monster_details(family,geometry_v2["geometry"],params)
    else:
        require(set(params)=={"detail_scale","fan_angle"}
                and num("detail_scale",.3,1.2) and num("fan_angle",.35,.9),"invalid foliage parameters")
        details=vegetation_details(family,geometry_v2["geometry"],params)
    geometry=copy.deepcopy(geometry_v2["geometry"])
    for field,parts in details.items():
        ids={p["id"] for p in geometry[field]}
        for p in parts:
            require(p["parent"] in ids and p["id"] not in ids,"invalid detail hierarchy")
            ids.add(p["id"])
        geometry[field].extend(parts)
    return {"schema":SCHEMA,"domain":domain,"family":family,"geometry":geometry,
            "added_part_ids":{k:[p["id"] for p in v] for k,v in details.items()},
            "scope":"planar_detail_layers_no_global_collision_occlusion_or_raster"}

def construct(domain,baseline_input,branch_edits,detail_params):
    return decorate(domain,v2.construct(domain,baseline_input,branch_edits),detail_params)

def compare(domain,family,group,index):
    previous=v2.compare(domain,family,group,index)
    old=previous["candidate"]
    q=old["input"]
    g=random.Random(int(digest(canonical([SCHEMA,old["sample_id"]]))[:16],16))
    params={"detail_scale":g.uniform(.85,1.1)}
    if domain=="monster":
        params.update(head_aspect=g.uniform(1.5,2),eye_side=g.choice((-1,1)))
    else:
        params.update(fan_angle=g.uniform(.35,.9))
    initial=params["detail_scale"]
    for factor in (1.,.8,.64,.512,.4096):
        params["detail_scale"]=initial*factor
        try:
            target=decorate(domain,old["target"],params)
        except ValueError as exc:
            if str(exc)!="clipped control hull":
                raise
            continue
        break
    else:
        raise ValueError("no safe detail candidate")
    inp={"operation":"refine_organic_details","domain":domain,
         "baseline_input":q["baseline_input"],"branch_edits":q["edits"],"detail_params":params}
    return {"schema":"A7_ORGANIC_DETAIL_COMPARISON_V1","baseline":previous["baseline"],
            "previous_candidate":old,
            "candidate":{"schema":"A7_ORGANIC_DETAIL_SAMPLE_V3","input":inp,"target":target,
                         "sample_id":digest(canonical({"input":inp,"target":target})),
                         "baseline_sample_id":previous["baseline"]["sample_id"],
                         "previous_sample_id":old["sample_id"],"provenance":old["provenance"],**FLAGS},
            "scope":"training_candidate_comparison_not_corpus",**FLAGS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--domain",required=True,choices=FAMILIES)
    p.add_argument("--family",required=True)
    p.add_argument("--seed",required=True,type=int)
    p.add_argument("--index",required=True,type=int)
    a=p.parse_args()
    try:
        print(json.dumps(compare(a.domain,a.family,a.seed,a.index),sort_keys=True))
    except ValueError as e:
        p.exit(2,f"organic detail rejected: {e}\n")

if __name__=="__main__":
    main()
