"""Opt-in paired geometry candidates for lots 007 and 008, training only."""
import argparse
import copy
import json
import random
from .foundation_geometry import canonical,digest,require,FLAGS
from . import geometry_contours as animals
from . import geometry_vegetation as plants
from .geometry_organic_branches import curved_tube

SCHEMA="A7_ORGANIC_BRANCH_REFINEMENT_V2"
COMPARISON="A7_ORGANIC_BRANCH_COMPARISON_V1"
FAMILIES={"monster":("hydra","serpent"),
          "vegetation":("broadleaf","willow")}
TRAIN_GROUPS={"monster":(7001,7002,7003,7004),
              "vegetation":(8001,8002,8003,8004)}

def eligible(domain,family,baseline):
    """Map branch ID to endpoint/radius tuples in every relevant view."""
    result={}
    if domain=="monster":
        s=baseline["skeleton"]
        radii=baseline["joint_radii"]
        for bone in s["bones"]:
            p,j=bone["parent"],bone["id"]
            if not j.startswith(("neck_","tail_") if family=="hydra" else ("body_",)):
                continue
            result["bone:"+j]=[(s[k][p],s[k][j],radii[p],radii[j])
                                for k in ("rest_joints_xy","posed_joints_xy")]
    else:
        nodes={n["id"]:n["xy"] for n in baseline["nodes"]}
        radii=baseline["node_radii"]
        for edge in baseline["edges"]:
            if edge["kind"] not in ("branch","twig"):
                continue
            a,b=edge["parent"],edge["id"]
            result["segment:"+b]=[(nodes[a],nodes[b],radii[a],radii[b])]
    require(bool(result),"no organic branches")
    return result

def baseline_target(domain,q):
    require(isinstance(q,dict) and q.get("family") in FAMILIES.get(domain,()),"unsupported refinement family")
    if domain=="monster":
        require(set(q)=={"operation","family","scale","bone_length_multipliers",
                         "joint_delta_rad","joint_width_multipliers"}
                and q["operation"]=="construct_articulated_contours","invalid monster baseline input")
        return animals.construct(q["family"],q["scale"],q["bone_length_multipliers"],
                                 q["joint_delta_rad"],q["joint_width_multipliers"])
    require(set(q)=={"operation","family","parameters"} and q["operation"]=="construct_plant_hierarchy",
            "invalid vegetation baseline input")
    return plants.construct(q["family"],q["parameters"])

def apply(domain,q,baseline,edits):
    segments=eligible(domain,q["family"],baseline)
    require(isinstance(edits,dict) and set(edits)==set(segments),"invalid refinement edit IDs")
    out=copy.deepcopy(baseline)
    fields=("rest_parts","posed_parts") if domain=="monster" else ("parts",)
    for j,field in enumerate(fields):
        parts={p["id"]:p for p in out[field]}
        for name,views in segments.items():
            e=edits[name]
            require(isinstance(e,dict) and set(e)=={"bend_fraction","mid_width_scale"},"invalid branch edit")
            parts[name]["program"]=curved_tube(*views[j],e["bend_fraction"],e["mid_width_scale"])
    return {"schema":SCHEMA,"domain":domain,"family":q["family"],
            "geometry":out,"edited_parts":sorted(segments),
            "scope":"planar_local_curves_preserved_anchors_no_global_collision_or_visibility"}

def construct(domain,q,edits):
    return apply(domain,q,baseline_target(domain,q),edits)

def compare(domain,family,group,index):
    require(domain in FAMILIES and family in FAMILIES[domain]
            and type(group) is int and group in TRAIN_GROUPS[domain]
            and type(index) is int and 0<=index<20,"outside refinement training scope")
    m=animals if domain=="monster" else plants
    row=m.make(family,group,index)
    q=row["input"];baseline=row["target"]
    g=random.Random(int(digest(canonical([SCHEMA,row["sample_id"]]))[:16],16))
    edits={}
    for name,views in eligible(domain,family,baseline).items():
        bend=g.choice((-1,1))*g.uniform(.055,.12)
        width=g.uniform(1.03,1.12)
        # One shared pair of parameters for rest and posed geometry.
        # Reduce proposed deviation only if its control hull is clipped.
        for attempt in range(8):
            f=2**(-attempt)
            actual={"bend_fraction":bend*f,"mid_width_scale":1+(width-1)*f}
            try:
                for v in views:
                    curved_tube(*v,actual["bend_fraction"],actual["mid_width_scale"])
            except ValueError as exc:
                if str(exc)!="clipped control hull":
                    raise
                continue
            edits[name]=actual
            break
        else:
            raise ValueError("no safe curved candidate for "+name)
    inp={"operation":"refine_organic_branches","domain":domain,
         "baseline_input":q,"edits":edits}
    target=apply(domain,q,baseline,edits)
    candidate={"schema":"A7_ORGANIC_BRANCH_SAMPLE_V2","input":inp,"target":target,
               "sample_id":digest(canonical({"input":inp,"target":target})),
               "baseline_sample_id":row["sample_id"],
               "provenance":{"domain":domain,"family":family,"seed_group":group,"index":index},
               **FLAGS}
    return {"schema":COMPARISON,"baseline":row,"candidate":candidate,
            "scope":"training_candidate_comparison_not_corpus",**FLAGS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--domain",choices=FAMILIES,required=True)
    p.add_argument("--family",required=True)
    p.add_argument("--seed",required=True,type=int)
    p.add_argument("--index",required=True,type=int)
    a=p.parse_args()
    try:
        print(json.dumps(compare(a.domain,a.family,a.seed,a.index),sort_keys=True))
    except ValueError as e:
        p.exit(2,f"organic refinement rejected: {e}\n")

if __name__=="__main__":
    main()
