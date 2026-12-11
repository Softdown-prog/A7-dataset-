"""V4 organic geometry candidates, retaining every V3 part."""
import argparse
import copy
import json
import math
from .foundation_geometry import canonical,digest,require,FLAGS
from .geometry_contours import add,direction,cubic,program
from . import geometry_organic_details as v3

SCHEMA="A7_ORGANIC_SILHOUETTE_REFINEMENT_V4"
FAMILIES=v3.FAMILIES

def tapered_tip(anchor,axis,length,width,bend):
    """Closed curved taper, affine axial sides and a rounded root.

    Both sides have the same axial coefficients and strictly ordered
    transverse coefficients except at their common pointed tip.
    """
    require(all(type(v) in (int,float) and math.isfinite(v) for v in (length,width,bend))
            and length>0 and 0<width<length*.5 and abs(bend)<=length*.35
            and math.isclose(math.hypot(*axis),1,abs_tol=1e-9),"invalid taper")
    n=[-axis[1],axis[0]]
    def p(x,y): return add(add(anchor,axis,x),n,y)
    a=p(0,width);z=p(length,bend)
    b=p(0,-width)
    return program([{"op":"moveTo","args":a},
        cubic(p(length/3,width),p(2*length/3,bend+width*.4),z),
        cubic(p(2*length/3,bend-width*.4),p(length/3,-width),b),
        cubic(p(-width,-width),p(-width,width),a),
        {"op":"closePath","args":[]}])

def head_appendages(anchor,axis,r,detail,params,name,family):
    w=r*detail["detail_scale"]
    n=[-axis[1],axis[0]]
    # Each root lies within the conservative inscribed diamond of the
    # V3 head; pointed ends project outward in the local head frame.
    specs=[("crest",-.35,.0,-1.,.0,.95,.18,.12)]
    if family=="hydra":
        specs += [("horn_left",-.16,-.42,-.6,-.8,1.35,.22,-.18),
                  ("horn_right",-.16,.42,-.6,.8,1.35,.22,.18)]
    else:
        specs += [("ridge",-.48,.35,-.8,.6,.85,.16,.10)]
    major=detail["head_aspect"]*w;minor=1.2*w
    out=[]
    for kind,x,y,dx,dy,L,W,B in specs:
        root=add(add(anchor,axis,x*major),n,y*minor)
        t=[dx*axis[0]+dy*n[0],dx*axis[1]+dy*n[1]]
        length=L*w*params["ornament_scale"]
        width=W*w*params["ornament_scale"]
        bend=B*w*params["ornament_scale"]
        require(abs(x)+abs(y)<1,"appendage root outside head")
        out.append({"id":kind+":"+name,"kind":kind,"parent":"head:"+name,
                    "anchor_xy":root,"axis":t,"length":length,"root_half_width":width,
                    "bend":bend,"program":tapered_tip(root,t,length,width,bend)})
    return out

def monster_additions(family,g,detail,params):
    s=g["skeleton"];parents={b["id"]:b["parent"] for b in s["bones"]}
    names=("neck_left_3","neck_center_3","neck_right_3") if family=="hydra" else ("head",)
    result={}
    for field,pos in (("rest_parts",s["rest_joints_xy"]),("posed_parts",s["posed_joints_xy"])):
        result[field]=[]
        for name in names:
            t,_=direction(pos[parents[name]],pos[name])
            result[field].extend(head_appendages(pos[name],t,g["joint_radii"][name],detail,params,name,family))
    return result

def canopy_additions(family,g,params):
    nodes={n["id"]:n["xy"] for n in g["nodes"]}
    result=[]
    for leaf in g["parts"]:
        if leaf["kind"]!="leaf": continue
        name=leaf["node_ids"][0];anchor=nodes[name]
        scale=leaf["length"]*params["canopy_scale"]
        # Three overlapping lobes share an interior witness at the
        # original branch anchor; no detached foliage.
        if family=="willow":
            axis=[0.,1.];major=scale*1.45;minor=scale*.46
        else:
            axis=leaf["axis"];major=scale*.9;minor=scale*.7
        n=[-axis[1],axis[0]]
        for j,side in enumerate((-1,0,1)):
            center=add(add(anchor,axis,major*(.32 if side==0 else .14)),n,minor*.42*side)
            require((.32 if side==0 else .14)+abs(.42*side)<1,"detached canopy lobe")
            result.append({"id":f"canopy:{name}:{j}","kind":"canopy_lobe",
                           "parent":"joint:"+name,"anchor_xy":anchor,"center_xy":center,
                           "axis":axis,"major":major,"minor":minor,
                           "program":v3.ellipse(center,axis,major,minor)})
    return {"parts":result}

def decorate(domain,target,detail,params):
    require(domain in FAMILIES and target.get("schema")==v3.SCHEMA
            and target.get("domain")==domain and target.get("family") in FAMILIES[domain],
            "invalid V3 target")
    key="ornament_scale" if domain=="monster" else "canopy_scale"
    require(isinstance(params,dict) and set(params)=={key}
            and type(params[key]) in (int,float) and math.isfinite(params[key])
            and .2<=params[key]<=1.2,"invalid silhouette scale")
    family=target["family"];g=copy.deepcopy(target["geometry"])
    additions=monster_additions(family,g,detail,params) if domain=="monster" else canopy_additions(family,g,params)
    for field,parts in additions.items():
        ids={p["id"] for p in g[field]}
        for p in parts:
            require(p["parent"] in ids and p["id"] not in ids,"invalid silhouette hierarchy")
            ids.add(p["id"])
        g[field].extend(parts)
    return {"schema":SCHEMA,"domain":domain,"family":family,"geometry":g,
            "added_part_ids":{field:[p["id"] for p in parts] for field,parts in additions.items()},
            "scope":"layered_planar_candidates_no_global_boolean_or_occlusion"}

def construct(domain,baseline_input,branch_edits,detail_params,silhouette_params):
    t=v3.construct(domain,baseline_input,branch_edits,detail_params)
    return decorate(domain,t,detail_params,silhouette_params)

def compare(domain,family,group,index):
    prev=v3.compare(domain,family,group,index)
    old=prev["candidate"];q=old["input"]
    key="ornament_scale" if domain=="monster" else "canopy_scale"
    for scale in (1.,.8,.64,.512,.4096,.32768,.262144):
        params={key:scale}
        try:
            target=decorate(domain,old["target"],q["detail_params"],params)
        except ValueError as exc:
            if str(exc)!="clipped control hull": raise
            continue
        break
    else: raise ValueError("no safe silhouette candidate")
    inp={**q,"operation":"refine_organic_silhouette","silhouette_params":params}
    return {"schema":"A7_ORGANIC_SILHOUETTE_COMPARISON_V1",
            "baseline":prev["baseline"],"previous_candidate":old,
            "candidate":{"schema":"A7_ORGANIC_SILHOUETTE_SAMPLE_V4",
                         "input":inp,"target":target,
                         "sample_id":digest(canonical({"input":inp,"target":target})),
                         "baseline_sample_id":prev["baseline"]["sample_id"],
                         "previous_sample_id":old["sample_id"],"provenance":old["provenance"],**FLAGS},
            "scope":"training_candidate_comparison_not_corpus",**FLAGS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--domain",required=True,choices=FAMILIES)
    p.add_argument("--family",required=True)
    p.add_argument("--seed",required=True,type=int)
    p.add_argument("--index",required=True,type=int)
    a=p.parse_args()
    try: print(json.dumps(compare(a.domain,a.family,a.seed,a.index),sort_keys=True))
    except ValueError as e: p.exit(2,f"silhouette rejected: {e}\n")

if __name__=="__main__": main()
