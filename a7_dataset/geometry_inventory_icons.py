"""Original stylized inventory UI pictograms, not functional objects."""
import hashlib
import random
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from .foundation_geometry import canonical,digest,require,FLAGS,SPLITS
from . import foundation_geometry as foundation
from .geometry_smoothing import orient,intersects,edges,signed_area

SCHEMA="A7_INVENTORY_ICON_CORPUS_V1"
ROW="A7_INVENTORY_ICON_SAMPLE_V1"
REQUEST="A7_INVENTORY_ICON_REQUEST_V1"
TARGET="A7_INVENTORY_PICTOGRAM_V1"
GRID=1000000
# Each profile is an original abstract, clockwise UI silhouette.
# Arrow symbols are graphic pictograms, not construction plans.
PROFILES={
    "reed": [[8,44],[64,44],[64,26],[92,50],[64,74],[64,56],[8,56]],
    "iron": [[8,38],[53,38],[53,15],[95,50],[53,85],[53,62],[8,62]],
    "bundle_badge": [[12,15],[76,15],[88,28],[88,85],[24,85],[12,72]],
    "quiver_badge": [[20,15],[80,15],[68,86],[32,86]],
    "pouch_badge": [[32,12],[68,12],[60,30],[86,55],[80,83],[20,83],[14,55],[40,30]],
    "buckle_badge": [[15,20],[85,20],[85,80],[15,80]],
    "book_badge": [[15,15],[75,15],[88,28],[88,85],[15,85]],
    "tag_badge": [[10,15],[65,15],[90,50],[65,85],[10,85]],
    "gem_badge": [[50,8],[90,35],[75,83],[25,83],[10,35]],
    "seal_badge": [[50,8],[82,20],[92,50],[80,80],[50,92],[20,80],[8,50],[20,20]],
}
FAMILIES=tuple(PROFILES)

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid icon request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def construct(vertices):
    require(isinstance(vertices,list) and 3<=len(vertices)<=16 and
            all(isinstance(p,list) and len(p)==2 and
                all(type(v) is int and 0<=v<=GRID for v in p) for p in vertices),
            "invalid icon vertices")
    pts=[tuple(p) for p in vertices];n=len(pts)
    require(len(set(pts))==n and signed_area(pts)>0,"invalid icon orientation")
    require(all(orient(pts[i-1],p,pts[(i+1)%n])!=0 for i,p in enumerate(pts)),"collinear icon corner")
    for i,(a,b) in enumerate(edges(pts)):
        for j,(c,d) in enumerate(edges(pts)):
            if j>i and j not in ((i+1)%n,(i-1)%n):
                require(not intersects(a,b,c,d),"self-intersecting icon")
    commands=[{"op":"moveTo","args":[v/GRID for v in vertices[0]]}]
    commands.extend({"op":"lineTo","args":[v/GRID for v in p]} for p in vertices[1:])
    commands.append({"op":"closePath","args":[]})
    return {"schema":TARGET,"grid":GRID,"outline":{"schema":"A7_CANVAS_GEOMETRY_V1",
             "coordinates":"normalized_xy_y_down","commands":commands},
            "bounds_grid":[min(p[0] for p in pts),min(p[1] for p in pts),
                           max(p[0] for p in pts),max(p[1] for p in pts)],
            "twice_area_grid_squared":int(2*signed_area(pts)),
            "scope":"abstract_inventory_pictogram_no_physics_or_real_dimensions"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    x,y=g.randint(80000,180000),g.randint(80000,180000)
    sx,sy=g.randint(3500,6500),g.randint(3500,6500)
    # Shear by a small signed integer slope in reference coordinates.
    shear=g.randint(-250,250)
    vertices=[[x+sx*u+shear*(v-50),y+sy*v] for u,v in PROFILES[family]]
    src={"operation":"inventory_pictogram","grid":GRID,"vertices_grid":vertices}
    target=construct(vertices)
    return {"schema":ROW,"sample_id":digest(canonical({"input":src,"target":target})),
            "input":src,"target":target,
            "measurements":{"family":family,"vertices":len(vertices),
                            "twice_area_grid_squared":target["twice_area_grid_squared"]},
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-inventory-icon-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate inventory-icon or input")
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
            require(row["sample_id"] not in seen,"duplicate inventory-icon")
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
        p.exit(2,f"inventory-icon corpus rejected: {e}\n")

if __name__=="__main__":
    main()
