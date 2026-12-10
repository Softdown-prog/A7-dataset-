"""Role-aligned structural metrics; invalid objects remain failures."""
import math
import numpy as np
from .composition import assemble

def set_f1(a,b):
    return 2*len(a&b)/(len(a)+len(b)) if a or b else 1.

def compare_structure(predicted,target):
    if predicted["size"] != target["size"]:
        raise ValueError("different object canvases")
    p={x["id"]:x for x in predicted["parts"]}
    t={x["id"]:x for x in target["parts"]}
    pe={(x["parent"],x["id"]) for x in p.values() if x["parent"] is not None}
    te={(x["parent"],x["id"]) for x in t.values() if x["parent"] is not None}
    _,_,_,pl,_=assemble(predicted)
    _,_,_,tl,_=assemble(target)
    pi={x["id"]:i for i,x in enumerate(predicted["parts"],1)}
    ti={x["id"]:i for i,x in enumerate(target["parts"],1)}
    roles=set(p)|set(t)
    part_iou=0.
    for role in set(p)&set(t):
        a,b=pl==pi[role],tl==ti[role]
        part_iou+=float((a&b).sum()/(a|b).sum())
    ps={(s["parent"],s["child"]):s["pixel"] for s in predicted["sockets"]}
    ts={(s["parent"],s["child"]):s["pixel"] for s in target["sockets"]}
    common=set(ps)&set(ts)
    distances=[math.dist(ps[e],ts[e]) for e in common]
    return {"part_count_exact":float(len(p)==len(t)),
            "role_f1":set_f1(set(p),set(t)),
            "edge_f1":set_f1(pe,te),
            "visible_part_iou":part_iou/len(roles),
            "shape_match_all_roles":sum(p[k]["primitive"]["formula"]==t[k]["primitive"]["formula"] for k in set(p)&set(t))/len(roles),
            "material_match_all_roles":sum(p[k]["primitive"]["material"]["name"]==t[k]["primitive"]["material"]["name"] for k in set(p)&set(t))/len(roles),
            "contact_edge_coverage":len(common)/len(ts),
            "contact_distance_px_matched":sum(distances)/len(distances) if distances else None,
            "contact_edges_matched":len(common)}
