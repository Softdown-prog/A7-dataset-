"""Original planar plant structures: rooted hierarchy and closed geometric parts."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical, digest, require, FLAGS, SPLITS
from . import foundation_geometry as foundation
from .geometry_contours import add, direction, cubic, program, disk, tube

SCHEMA = "A7_VEGETATION_CORPUS_V1"
ROW = "A7_VEGETATION_SAMPLE_V1"
REQUEST = "A7_VEGETATION_REQUEST_V1"
TARGET = "A7_PLANT_HIERARCHY_V1"

# Each primary branch: stem node index (0=base, 4=tip), relative lateral
# displacement and relative vertical displacement (y down).
# Schematic growth habits, not botanical species or physically simulated growth.
PROFILES = {
    "broadleaf": ((2,-.85,-.22),(2,.85,-.22),(3,-.62,-.27),(3,.62,-.27)),
    "conifer": ((1,-.95,.06),(1,.95,.06),(2,-.72,.04),(2,.72,.04),(3,-.42,.02),(3,.42,.02)),
    "willow": ((3,-.95,.16),(3,.95,.16),(4,-.68,.26),(4,.68,.26)),
    "palm": ((4,-1.,.09),(4,1.,.09),(4,-.66,-.13),(4,.66,-.13)),
    "shrub": ((0,-.85,-.38),(0,.85,-.38),(1,-.65,-.34),(1,.65,-.34)),
    "fern": ((1,-.83,-.08),(1,.83,-.08),(2,-.72,-.12),(2,.72,-.12),(3,-.45,-.13),(3,.45,-.13)),
    "reed": ((1,-.42,-.35),(2,.52,-.31),(3,-.30,-.22)),
    "grass_tuft": ((0,-.72,-.65),(0,.72,-.65),(0,-.35,-.82),(0,.35,-.82)),
    "climbing_vine": ((1,-.36,-.13),(2,.42,-.18),(3,-.45,-.18),(4,.34,-.10)),
    "flowering_stem": ((1,-.52,-.18),(2,.52,-.18),(3,-.35,-.12)),
}
FAMILIES = tuple(PROFILES)
# Only selected woody and frond habits have secondary branches.
SECONDARY = frozenset(("broadleaf", "conifer", "willow", "palm", "shrub", "fern"))
NARROW = frozenset(("conifer", "palm", "fern", "reed", "grass_tuft"))
RANGES = {
    "height": (.32,.44), "spread": (.12,.21), "lean": (-.045,.045),
    "width_factor": (.16,.28), "leaf_length": (.028,.052),
    "leaf_width_ratio": (.20,.42), "branch_scale": (.85,1.05),
    "root_scale": (.85,1.10),
}
LEVELS = (0.,.28,.55,.78,1.)

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid vegetation request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def number(value,lo,hi):
    return type(value) in (int,float) and math.isfinite(value) and lo<=value<=hi

def leaf(anchor,t,length,width):
    """Closed pointed lens; anchor lies strictly inside the lens."""
    require(length>0 and width>0,"invalid leaf dimensions")
    n=[-t[1],t[0]]
    base=add(anchor,t,-.20*length)
    tip=add(anchor,t,.80*length)
    c1=add(add(base,t,length/3),n,width)
    c2=add(add(tip,t,-length/3),n,width)
    c3=add(add(tip,t,-length/3),n,-width)
    c4=add(add(base,t,length/3),n,-width)
    return program([{"op":"moveTo","args":base},
                    cubic(c1,c2,tip),cubic(c3,c4,base),
                    {"op":"closePath","args":[]}])

def construct(family,params):
    require(family in PROFILES and isinstance(params,dict) and set(params)==set(RANGES),
            "invalid plant request")
    require(all(number(params[k],*bounds) for k,bounds in RANGES.items()),"parameter outside bounds")
    h,s,lean=(params[k] for k in ("height","spread","lean"))
    nodes={};edges=[];parts=[];contacts=[]
    def node(name,parent,kind,xy):
        require(name not in nodes and (parent in nodes if parent is not None else not nodes),
                "invalid plant topology")
        require(all(math.isfinite(v) and .04<=v<=.96 for v in xy),"clipped plant node")
        nodes[name]={"id":name,"parent":parent,"kind":kind,"xy":xy}
        if parent is not None:
            length=math.dist(nodes[parent]["xy"],xy)
            require(length>.015,"degenerate plant segment")
            edges.append({"id":name,"parent":parent,"kind":kind,"length":length})
        return name
    root=node("base",None,"base",[.5,.76])
    # Rooted, bent stem with four segments and explicit branching pivots.
    stem=[root]
    for i,f in enumerate(LEVELS[1:],1):
        curve=lean*f*f
        if family=="climbing_vine":
            curve+=.035*math.sin(f*2*math.pi)
        stem.append(node(f"stem_{i}",stem[-1],"stem",[.5+curve,.76-h*f]))
    tips=[]
    for i,(level,dx,dy) in enumerate(PROFILES[family],1):
        parent=stem[level];a=nodes[parent]["xy"];v=params["branch_scale"]
        name=node(f"branch_{i}",parent,"branch",[a[0]+s*dx*v,a[1]+h*dy*v])
        tips.append(name)
        if family in SECONDARY:
            b=nodes[name]["xy"];sign=1 if dx>0 else -1
            # A second-order branch, attached to the primary tip.
            side=1 if family=="willow" else -1
            child=node(f"twig_{i}",name,"twig",[b[0]+sign*s*.16,b[1]+side*h*.12])
            tips.append(child)
    # Explicit below-base supports (schematic roots, not subterranean physics).
    for sign,label in ((-1,"left"),(1,"right")):
        v=params["root_scale"]
        name=node("root_"+label,root,"root",[.5+sign*.085*v,.76+.055*v])
        node("root_tip_"+label,name,"root",[.5+sign*.125*v,.76+.09*v])
    incident={name:[] for name in nodes}
    for edge in edges:
        for name in (edge["id"],edge["parent"]):
            incident[name].append(edge["length"])
    # Relative radii taper by part role; cap by every incident segment.
    taper={"base":1.,"stem":.85,"branch":.62,"twig":.43,"root":.62}
    radii={}
    for name,n in nodes.items():
        factor=taper[n["kind"]]
        if n["kind"]=="stem":
            factor*=1.-.10*int(name.rsplit("_",1)[1])
        if family in ("reed","grass_tuft","fern","climbing_vine"):
            factor*=.65
        radii[name]=min(incident[name])*params["width_factor"]*factor
    for edge in edges:
        a,b=edge["parent"],edge["id"]
        part="segment:"+b
        parts.append({"id":part,"kind":edge["kind"],"node_ids":[a,b],
                      "program":tube(nodes[a]["xy"],nodes[b]["xy"],radii[a],radii[b])})
        for name in (a,b):
            contacts.append({"part":part,"with":"joint:"+name,"anchor_xy":nodes[name]["xy"]})
    for name,n in nodes.items():
        parts.append({"id":"joint:"+name,"kind":"joint","node_ids":[name],
                      "program":disk(n["xy"],radii[name])})
    # Leaves follow the segment direction except on reed/grass, which use a
    # narrow lens. Their anchor is inside the closed region, not just on a tip.
    for name in tips+[stem[-1]]:
        b=nodes[name]["xy"];a=nodes[nodes[name]["parent"]]["xy"]
        t,_=direction(a,b)
        length=params["leaf_length"]*(1.18 if family in NARROW else 1.)
        width=length*params["leaf_width_ratio"]*(.45 if family in NARROW else 1.)
        ident="leaf:"+name
        parts.append({"id":ident,"kind":"leaf","node_ids":[name],
                      "axis":t,"length":length,"control_width":width,
                      "program":leaf(b,t,length,width)})
        contacts.append({"part":ident,"with":"joint:"+name,"anchor_xy":b})
    if family=="flowering_stem":
        b=nodes[stem[-1]]["xy"]
        ident="flower:"+stem[-1]
        parts.append({"id":ident,"kind":"flower_head","node_ids":[stem[-1]],
                      "program":disk(b,params["leaf_length"]*.45)})
        contacts.append({"part":ident,"with":"joint:"+stem[-1],"anchor_xy":b})
    return {"schema":TARGET,"root":root,"nodes":list(nodes.values()),"edges":edges,
            "node_radii":radii,"parts":parts,"contacts":contacts,
            "composition":"independent_filled_paths_union_intent_no_boolean_outline",
            "scope":"schematic_planar_vegetation_no_raster_or_growth_simulation"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,
            "invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    params={k:g.uniform(*bounds) for k,bounds in RANGES.items()}
    src={"operation":"construct_plant_hierarchy","family":family,"parameters":params}
    target=construct(family,params)
    metrics={"nodes":len(target["nodes"]),"edges":len(target["edges"]),
             "closed_parts":len(target["parts"]),"contacts":len(target["contacts"]),
             "leaf_count":sum(p["kind"]=="leaf" for p in target["parts"]),
             "secondary_branches":sum(e["kind"]=="twig" for e in target["edges"])}
    return {"schema":ROW,"sample_id":digest(canonical({"input":src,"target":target})),
            "input":src,"target":target,"measurements":metrics,
            "provenance":{"source":"original_analytic_formula","seed_group":group,"index":index},**FLAGS}

def rows(spec,split):
    for group in spec[split+"_seeds"]:
        for family in FAMILIES:
            for i in range(spec["per_family_per_seed"]):
                yield {**make(family,group,i),"split":split}

def build(spec,output):
    spec=config(spec);output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-vegetation-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate vegetation or input")
                    seen.add(key);inputs.add(src);n+=1
                    raw=canonical(row)+b"\n";f.write(raw);h.update(raw)
            parts[split]={"path":split+".jsonl","count":n,"sha256":h.hexdigest(),
                          "per_family":len(spec[split+"_seeds"])*spec["per_family_per_seed"]}
        meta={"schema":SCHEMA,"request":spec,"request_sha256":digest(canonical(spec)),
              "families":list(FAMILIES),"splits":parts,"count":len(seen),
              "protocol":"seed_group_in_domain","rgb_rendered":False,"png_written":False,
              "official_test_accessed":False,"exact_duplicates_checked":True,**FLAGS}
        (stage/"corpus.json").write_bytes(canonical(meta)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return meta
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def verify(root,split):
    require(split in SPLITS,"unsupported split")
    root=Path(root).resolve()
    def safe(name):
        p=root/name
        require(not p.is_symlink() and p.resolve().is_relative_to(root),"unsafe path")
        return p
    meta=json.loads(safe("corpus.json").read_bytes());spec=config(meta["request"])
    require(meta["schema"]==SCHEMA and meta["request_sha256"]==digest(canonical(spec))
            and meta["families"]==list(FAMILIES) and set(meta["splits"])==set(SPLITS)
            and all(meta.get(k) is v for k,v in {**FLAGS,"rgb_rendered":False,"png_written":False,
                       "official_test_accessed":False,"exact_duplicates_checked":True}.items()),"invalid corpus")
    m=meta["splits"][split];require(m["path"]==split+".jsonl","invalid manifest")
    h=hashlib.sha256();n=0;seen=set();expected=iter(rows(spec,split))
    with safe(m["path"]).open("rb") as f:
        for raw in f:
            row=next(expected,None)
            require(row is not None and raw==canonical(row)+b"\n","row mismatch")
            require(row["sample_id"] not in seen,"duplicate vegetation")
            seen.add(row["sample_id"]);n+=1;h.update(raw)
    require(next(expected,None) is None and n==m["count"] and h.hexdigest()==m["sha256"],"manifest mismatch")
    return {"split":split,"count":n,"sha256":h.hexdigest(),"other_manifest_read":False,**FLAGS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    b=sub.add_parser("build");b.add_argument("--request",type=Path,required=True);b.add_argument("--output",required=True)
    v=sub.add_parser("verify");v.add_argument("--corpus",required=True);v.add_argument("--split",choices=SPLITS,required=True)
    a=p.parse_args()
    try:
        r=build(json.loads(a.request.read_bytes()),a.output) if a.cmd=="build" else verify(a.corpus,a.split)
        print(json.dumps(r))
    except (ValueError,OSError,KeyError,TypeError) as e:
        p.exit(2,f"vegetation corpus rejected: {e}\n")

if __name__=="__main__":
    main()
