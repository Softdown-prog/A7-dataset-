"""Decorative fantasy staff icons with semantic crown, shaft and ornament layers."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical,digest,require,FLAGS,SPLITS
from . import foundation_geometry as foundation
from .geometry_inventory_icons import construct as polygon
from .geometry_smoothing import orient
SCHEMA="A7_FANTASY_STAFF_CORPUS_V1"
ROW="A7_FANTASY_STAFF_SAMPLE_V1"
REQUEST="A7_FANTASY_STAFF_REQUEST_V1"
TARGET="A7_FANTASY_STAFF_ICON_V1"
GRID=1000000
# Abstract icon templates. Crown coordinates in reference units;
# all close along a horizontal base at y=38, containing x=50.
CROWNS={
 "diamond":[[50,4],[76,20],[58,38],[42,38],[24,20]],
 "fork":[[20,8],[40,18],[50,10],[60,18],[80,8],[75,29],[58,38],[42,38],[25,29]],
 "leaf":[[50,5],[75,12],[80,25],[58,38],[42,38],[20,25],[25,12]],
 "star":[[50,4],[60,15],[80,16],[66,26],[72,34],[58,38],[42,38],[28,34],[34,26],[20,16],[40,15]],
 "crown":[[20,8],[38,18],[50,5],[62,18],[80,8],[74,30],[58,38],[42,38],[26,30]],
}
# Fifteen identity candidates, five silhouettes plus independent proportions.
PROFILES={
 "branch":("fork",8), "ivy":("leaf",7), "moss":("leaf",11), "willow":("fork",5),
 "apprentice":("diamond",7), "astral":("star",6), "breeze":("leaf",6),
 "ember":("crown",8), "frost":("diamond",9), "moon":("fork",7),
 "stone":("diamond",12), "storm":("star",10), "sun":("crown",10),
 "thorn":("fork",9), "tide":("leaf",9),
}
FAMILIES=tuple(PROFILES)
def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid staff icon request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def construct(crown,shaft,ornament):
    """Layered schematic icon; exact edge contact and convex ornament inclusion."""
    shapes=[polygon(p) for p in (crown,shaft,ornament)]
    cx,cy,CX,CY=shapes[0]["bounds_grid"]
    sx,sy,SX,SY=shapes[1]["bounds_grid"]
    require(shaft==[[sx,sy],[SX,sy],[SX,SY],[sx,SY]],"rectangular shaft required")
    require(CY==sy and sx<SX,"crown and shaft vertical contact")
    bases=[(a,b) for a,b in zip(crown,crown[1:]+crown[:1])
           if a[1]==b[1]==CY and min(a[0],b[0])<=sx<SX<=max(a[0],b[0])]
    require(len(bases)==1,"shaft not attached to crown base")
    # Ornament is a separate overlay on the rectangular shaft.
    require(all(sx<p[0]<SX and sy<p[1]<SY for p in ornament),"ornament outside shaft")
    parts=[{"id":name,"layer":j,"program":shape["outline"],"bounds_grid":shape["bounds_grid"],
            "twice_area_grid_squared":shape["twice_area_grid_squared"]}
           for j,(name,shape) in enumerate(zip(("shaft","crown","ornament"),(shapes[1],shapes[0],shapes[2])))]
    return {"schema":TARGET,"grid":GRID,"parts":parts,
            "contacts":[{"first":"crown","second":"shaft","kind":"shared_edge",
                         "segment_grid":[[sx,sy],[SX,sy]]},
                        {"first":"ornament","second":"shaft","kind":"contained_overlay"}],
            "scope":"decorative_layered_planar_icon_no_physics"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    shape,width=PROFILES[family]
    x,y=g.randint(140000,220000),g.randint(50000,100000)
    sx,sy=g.randint(5000,7000),g.randint(6500,8500)
    # Width means full reference band width; crown base spans [42,58].
    left=50-width//2;right=left+width
    crown=[[x+sx*u,y+sy*v] for u,v in CROWNS[shape]]
    a,b=x+sx*left,x+sx*right
    c,d=y+38*sy,y+g.randint(85,95)*sy
    shaft=[[a,c],[b,c],[b,d],[a,d]]
    mx=(a+b)//2;my=g.randint(c+(d-c)//4,c+(d-c)//2)
    rx=(b-a)//4;ry=g.randint(2,4)*sy
    ornament=[[mx,my-ry],[mx+rx,my],[mx,my+ry],[mx-rx,my]]
    q={"operation":"construct_fantasy_staff_icon","grid":GRID,"crown_grid":crown,
       "shaft_grid":shaft,"ornament_grid":ornament}
    t=construct(crown,shaft,ornament)
    return {"schema":ROW,"sample_id":digest(canonical({"input":q,"target":t})),
            "input":q,"target":t,"measurements":{"family":family,"crown_profile":shape,"parts":3},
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-fantasy-staff-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate fantasy-staff or input")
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
            require(row["sample_id"] not in seen,"duplicate fantasy-staff")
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
        p.exit(2,f"fantasy-staff corpus rejected: {e}\n")

if __name__=="__main__":
    main()
