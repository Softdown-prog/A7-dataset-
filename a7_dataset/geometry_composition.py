"""Original constrained planar compositions; no raster, physics or game assets."""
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

SCHEMA="A7_COMPOSITION_CORPUS_V1"
ROW="A7_COMPOSITION_SAMPLE_V1"
REQUEST="A7_COMPOSITION_REQUEST_V1"
TARGET="A7_CONSTRAINED_SCENE_V1"
EPS=1e-9

# Each element: semantic id, group, shape, reference bounds x0,y0,x1,y1.
# Relations: upper/lower support, left/right touch, inner/outer containment.
# Zones are required clear in XY, not physical walkability claims.
def rect(name,group,x,y,X,Y):
    return (name,group,"rect",x,y,X,Y)

def tri(name,group,x,y,X,Y):
    return (name,group,"triangle",x,y,X,Y)

def layout(parts,support=(),touch=(),inside=(),zones=(),mirror=()):
    return dict(parts=parts,support=support,touch=touch,inside=inside,zones=zones,mirror=mirror)

LAYOUTS={
 "gate":layout((
    rect("floor","ground",8,84,92,90),rect("left","gate",12,32,25,84),
    rect("right","gate",75,32,88,84),rect("lintel","gate",12,20,88,32)),
    support=(("left","floor"),("right","floor"),("lintel","left"),("lintel","right")),
    zones=(("passage",25,32,75,84),),mirror=(("left","right"),)),
 "bridge":layout((
    rect("ground","ground",12,85,88,91),rect("left","bridge",20,45,32,85),
    rect("right","bridge",68,45,80,85),rect("deck","bridge",10,35,90,45),
    rect("post_left","rail",20,22,25,35),rect("post_right","rail",75,22,80,35),
    rect("rail","rail",20,17,80,22)),
    support=(("left","ground"),("right","ground"),("deck","left"),("deck","right"),
             ("post_left","deck"),("post_right","deck"),("rail","post_left"),("rail","post_right")),
    zones=(("under_bridge",32,45,68,85),),mirror=(("left","right"),("post_left","post_right"))),
 "market":layout((
    rect("floor","ground",10,76,90,82),rect("left","stall",18,30,24,76),
    rect("right","stall",76,30,82,76),tri("roof","stall",10,12,90,30),
    rect("cabinet","counter",30,67,70,76),rect("counter","counter",24,57,76,67)),
    support=(("left","floor"),("right","floor"),("roof","left"),("roof","right"),
             ("cabinet","floor"),("counter","cabinet")),
    touch=(("left","counter"),("counter","right")),
    zones=(("display_opening",24,30,76,57),),mirror=(("left","right"),)),
 "watchtower":layout((
    rect("floor","ground",10,80,90,86),rect("left","tower",25,42,35,80),
    rect("right","tower",65,42,75,80),rect("deck","tower",18,35,82,42),
    rect("hut","tower",25,18,75,35),tri("roof","tower",18,7,82,18),
    rect("door","detail",44,23,56,35)),
    support=(("left","floor"),("right","floor"),("deck","left"),("deck","right"),
             ("hut","deck"),("roof","hut")),inside=(("door","hut"),),
    zones=(("under_tower",35,42,65,80),),mirror=(("left","right"),)),
 "dock":layout((
    rect("ground","ground",8,80,92,86),rect("left","dock",18,48,28,80),
    rect("right","dock",72,48,82,80),rect("deck","dock",10,40,90,48),
    rect("crate_a","cargo",30,25,45,40),rect("crate_b","cargo",45,25,60,40),
    rect("crate_top","cargo",34,15,45,25)),
    support=(("left","ground"),("right","ground"),("deck","left"),("deck","right"),
             ("crate_a","deck"),("crate_b","deck"),("crate_top","crate_a")),
    touch=(("crate_a","crate_b"),),zones=(("under_dock",28,48,72,80),),
    mirror=(("left","right"),)),
 "camp":layout((
    rect("floor","ground",8,80,92,86),tri("tent","shelter",12,30,54,80),
    rect("left","table",65,60,70,80),rect("right","table",82,60,87,80),
    rect("top","table",62,55,90,60)),
    support=(("tent","floor"),("left","floor"),("right","floor"),("top","left"),("top","right")),
    zones=(("aisle",54,30,62,80),)),
 "forge":layout((
    rect("floor","ground",8,80,92,86),rect("furnace","forge",12,32,42,80),
    rect("chimney","forge",20,12,34,32),rect("door","detail",19,55,35,75),
    rect("base","anvil",62,65,80,80),rect("top","anvil",54,55,88,65)),
    support=(("furnace","floor"),("chimney","furnace"),("base","floor"),("top","base")),
    inside=(("door","furnace"),),zones=(("aisle",42,32,54,80),)),
 "storage":layout((
    rect("floor","ground",8,80,92,86),rect("left","rack",12,20,18,80),
    rect("right","rack",82,20,88,80),rect("upper","rack",18,35,82,41),
    rect("lower","rack",18,62,82,68),rect("box_a","cargo",24,20,42,35),
    rect("box_b","cargo",55,45,75,62)),
    support=(("left","floor"),("right","floor"),("box_a","upper"),("box_b","lower")),
    touch=(("left","upper"),("upper","right"),("left","lower"),("lower","right")),
    zones=(("free_shelf",42,20,82,35),),mirror=(("left","right"),)),
 "equipment_rack":layout((
    rect("floor","ground",8,80,92,86),rect("left","rack",12,25,18,80),
    rect("right","rack",82,25,88,80),rect("shelf","rack",18,70,82,76),
    rect("pommel","sword",28,64,36,70),rect("grip","sword",30,48,34,64),
    rect("guard","sword",24,43,40,48),rect("blade","sword",29,12,35,43),
    rect("shield","shield",56,35,76,70),rect("boss","detail",62,46,70,54)),
    support=(("left","floor"),("right","floor"),("pommel","shelf"),("grip","pommel"),
             ("guard","grip"),("blade","guard"),("shield","shelf")),
    touch=(("left","shelf"),("shelf","right")),inside=(("boss","shield"),),
    zones=(("between_equipment",40,25,56,70),),mirror=(("left","right"),)),
 "garden":layout((
    rect("floor","ground",8,80,92,86),rect("bed_left","garden",12,72,38,80),
    rect("bed_right","garden",62,72,88,80),rect("stem_left","plant_left",23,45,27,72),
    rect("stem_right","plant_right",73,45,77,72),
    tri("crown_left","plant_left",12,22,38,45),tri("crown_right","plant_right",62,22,88,45)),
    support=(("bed_left","floor"),("bed_right","floor"),("stem_left","bed_left"),
             ("stem_right","bed_right"),("crown_left","stem_left"),("crown_right","stem_right")),
    zones=(("garden_path",38,22,62,80),),
    mirror=(("bed_left","bed_right"),("stem_left","stem_right"),("crown_left","crown_right"))),
}
FAMILIES=tuple(LAYOUTS)
RANGES={"width":(.66,.88),"height":(.66,.88),"center_x":(.46,.54),
        "center_y":(.46,.54),"horizontal_warp":(-.24,.24),"vertical_warp":(-.24,.24)}

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid composition request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def number(v,lo,hi):
    return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi

def transform(x,y,p):
    u,v=x/100-.5,y/100-.5
    # Strictly monotonic axis warps preserve ordering and shared boundaries.
    # Horizontal odd symmetry preserves mirrored left/right layouts.
    u=u+p["horizontal_warp"]*u*(1.-2.*abs(u))
    v=v+p["vertical_warp"]*(.25-v*v)
    return [p["center_x"]+p["width"]*u,p["center_y"]+p["height"]*v]

def bounds(points):
    return [min(p[0] for p in points),min(p[1] for p in points),
            max(p[0] for p in points),max(p[1] for p in points)]

def contains(poly,p):
    return all((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])>=-EPS
               for a,b in zip(poly,poly[1:]+poly[:1]))

def area(poly):
    return .5*sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1]))

def program(poly):
    return {"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
            "commands":[{"op":"moveTo","args":poly[0]}]+
            [{"op":"lineTo","args":p} for p in poly[1:]]+
            [{"op":"closePath","args":[]}]}

def construct(family,params):
    require(family in LAYOUTS and isinstance(params,dict) and set(params)==set(RANGES),
            "invalid composition request")
    require(all(number(params[k],*b) for k,b in RANGES.items()),"invalid parameter")
    spec=LAYOUTS[family];parts=[];by_id={}
    for name,group,shape,x,y,X,Y in spec["parts"]:
        raw=[(x,y),(X,y),(X,Y),(x,Y)] if shape=="rect" else [((x+X)/2,y),(X,Y),(x,Y)]
        poly=[transform(a,b,params) for a,b in raw]
        require(name not in by_id and area(poly)>EPS and all(.01<=v<=.99 for pt in poly for v in pt),
                "invalid component")
        part={"id":name,"group":group,"shape":shape,"polygon_xy":poly,
              "bounds_xy":bounds(poly),"layer":len(parts),"program":program(poly)}
        parts.append(part);by_id[name]=part
    relations=[]
    for kind in ("support","touch","inside"):
        for first,second in spec[kind]:
            a,b=by_id[first],by_id[second]
            x,y,X,Y=a["bounds_xy"];u,v,U,V=b["bounds_xy"]
            if kind=="support":
                lo,hi=max(x,u),min(X,U)
                require(abs(Y-v)<EPS and hi-lo>EPS,"invalid vertical support")
                anchor=[(lo+hi)/2,(Y+v)/2]
            elif kind=="touch":
                lo,hi=max(y,v),min(Y,V)
                require(abs(X-u)<EPS and hi-lo>EPS,"invalid lateral contact")
                anchor=[(X+u)/2,(lo+hi)/2]
            else:
                require(all(contains(b["polygon_xy"],p) for p in a["polygon_xy"]) and a["layer"]>b["layer"],
                        "invalid contained detail")
                anchor=[(x+X)/2,(y+Y)/2]
            require(contains(a["polygon_xy"],anchor) and contains(b["polygon_xy"],anchor),
                    "contact outside polygon")
            relations.append({"kind":kind,"first":first,"second":second,"anchor_xy":anchor})
    zones=[]
    for name,x,y,X,Y in spec["zones"]:
        a,b=transform(x,y,params),transform(X,Y,params)
        for part in parts:
            u,v,U,V=part["bounds_xy"]
            require(min(b[0],U)-max(a[0],u)<=EPS or min(b[1],V)-max(a[1],v)<=EPS,
                    "clearance intersects part bounds")
        zones.append({"id":name,"bounds_xy":[*a,*b],"area":(b[0]-a[0])*(b[1]-a[1])})
    for first,second in spec["mirror"]:
        a=by_id[first]["polygon_xy"];b=by_id[second]["polygon_xy"]
        reflected=[[2*params["center_x"]-p[0],p[1]] for p in a]
        require(len(a)==len(b) and all(any(math.dist(q,p)<EPS for p in b) for q in reflected),
                "symmetry mismatch")
        relations.append({"kind":"mirror","first":first,"second":second,"axis_x":params["center_x"]})
    # All parts belong to a connected contact graph, excluding mirror edges.
    reached={parts[0]["id"]}
    for _ in parts:
        for rel in relations:
            if rel["kind"]!="mirror" and reached.intersection((rel["first"],rel["second"])):
                reached.update((rel["first"],rel["second"]))
    require(len(reached)==len(parts),"disconnected composition")
    return {"schema":TARGET,"parts":parts,"relations":relations,"clearance_zones":zones,
            "layer_order":[p["id"] for p in parts],
            "scope":"schematic_planar_layout_no_physics_or_global_collision"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    params={k:g.uniform(*b) for k,b in RANGES.items()}
    src={"operation":"construct_constrained_scene","family":family,"parameters":params}
    target=construct(family,params)
    metrics={"parts":len(target["parts"]),"relations":len(target["relations"]),
             "clearance_zones":len(target["clearance_zones"]),
             "groups":len({p["group"] for p in target["parts"]})}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-composition-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate composition or input")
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
    m=meta["splits"][split]
    counts={s:len(spec[s+"_seeds"])*spec["per_family_per_seed"] for s in SPLITS}
    require(meta["protocol"]=="seed_group_in_domain" and meta["count"]==sum(counts.values())*len(FAMILIES)
            and all(meta["splits"][s]["per_family"]==counts[s] and meta["splits"][s]["count"]==counts[s]*len(FAMILIES) for s in SPLITS)
            and m["path"]==split+".jsonl","invalid manifest")
    h=hashlib.sha256();n=0;seen=set();expected=iter(rows(spec,split))
    with safe(m["path"]).open("rb") as f:
        for raw in f:
            row=next(expected,None)
            require(row is not None and raw==canonical(row)+b"\n","row mismatch")
            require(row["sample_id"] not in seen,"duplicate composition")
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
        p.exit(2,f"composition corpus rejected: {e}\n")

if __name__=="__main__":
    main()
