"""Original selective corner smoothing with exact rational safety checks."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical, digest, require, FLAGS, SPLITS
from . import foundation_geometry as foundation

SCHEMA="A7_SMOOTH_CONTOUR_CORPUS_V1"
ROW="A7_SMOOTH_CONTOUR_SAMPLE_V1"
REQUEST="A7_SMOOTH_CONTOUR_REQUEST_V1"
TARGET="A7_SELECTIVE_QUADRATIC_SMOOTHING_V1"
GRID=1000000
# Original schematic clockwise outlines and indices of preserved corners.
LAYOUTS={
    "pebble": [[[10,35],[35,10],[70,15],[90,40],[80,75],[45,90],[15,70]],[]],
    "leaf": [[[50,5],[78,30],[85,60],[65,82],[50,95],[25,75],[15,45],[30,20]],[0,4]],
    "shield": [[[15,10],[85,10],[90,45],[75,75],[50,95],[25,75],[10,45]],[4]],
    "blade": [[[50,5],[66,25],[64,72],[78,80],[78,90],[22,90],[22,80],[36,72],[34,25]],[0,3,4,5,6]],
    "horn": [[[10,20],[40,10],[70,20],[90,55],[80,90],[65,55],[40,40],[10,45]],[4]],
    "boot": [[[20,5],[55,5],[60,50],[85,60],[95,80],[80,95],[10,95],[5,80],[18,55]],[0,1]],
    "wing": [[[10,25],[40,5],[90,10],[75,35],[90,45],[65,60],[75,80],[40,95],[10,75]],[2,4,6]],
    "claw": [[[20,10],[55,10],[80,35],[90,85],[62,64],[50,45],[35,50],[20,80],[10,45]],[3,7]],
    "cloth": [[[10,10],[45,20],[90,10],[75,55],[90,90],[50,80],[10,90],[25,55]],[]],
    "organic_plate": [[[10,20],[50,5],[90,20],[80,45],[95,75],[50,95],[5,75],[20,45]],[0,2]],
}
FAMILIES=tuple(LAYOUTS)

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid smoothing request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def orient(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def edges(points):
    return list(zip(points,points[1:]+points[:1]))

def signed_area(points):
    return sum((a[0]*b[1]-a[1]*b[0] for a,b in edges(points)),Fraction(0))/2

def between(a,b,p):
    return orient(a,b,p)==0 and all(min(a[k],b[k])<=p[k]<=max(a[k],b[k]) for k in (0,1))

def intersects(a,b,c,d):
    x,y=orient(a,b,c),orient(a,b,d)
    z,w=orient(c,d,a),orient(c,d,b)
    return ((x*y<0 and z*w<0) or between(a,b,c) or between(a,b,d)
            or between(c,d,a) or between(c,d,b))

def in_triangle(p,tri):
    signs=[orient(a,b,p) for a,b in edges(tri)]
    return all(v>=0 for v in signs) or all(v<=0 for v in signs)

def triangle_overlap(a,b):
    return (any(intersects(p,q,x,y) for p,q in edges(a) for x,y in edges(b))
            or in_triangle(a[0],b) or in_triangle(b[0],a))

def lerp(a,b,t):
    return tuple(Fraction(x)+(y-x)*t for x,y in zip(a,b))

def rat(v):
    v=Fraction(v)
    return [v.numerator,v.denominator]

def rat_point(p):
    return [rat(v) for v in p]

def construct(vertices,trim_sixteenths):
    """Simple clockwise polygon, selective quadratic rounding; reject unsafe neighborhoods."""
    require(isinstance(vertices,list) and 3<=len(vertices)<=32,"invalid vertex count")
    require(all(isinstance(p,list) and len(p)==2 and
                all(type(v) is int and 0<=v<=GRID for v in p) for p in vertices),"invalid vertex")
    require(isinstance(trim_sixteenths,list) and len(trim_sixteenths)==len(vertices)
            and all(type(v) is int and 0<=v<=4 for v in trim_sixteenths),"invalid trim")
    points=[tuple(p) for p in vertices];n=len(points);sides=edges(points)
    require(len(set(points))==n and signed_area(points)>0,"clockwise simple input required")
    require(all(orient(points[i-1],p,points[(i+1)%n])!=0 for i,p in enumerate(points)),
            "collinear corner unsupported")
    for i,(a,b) in enumerate(sides):
        for j,(c,d) in enumerate(sides):
            if j>i and j not in ((i-1)%n,(i+1)%n):
                require(not intersects(a,b,c,d),"self-intersecting source")
    entry=[];exit=[];triangles={};removed=Fraction(0);corners=[]
    for i,p in enumerate(points):
        f=Fraction(trim_sixteenths[i],16)
        a=lerp(p,points[i-1],f);b=lerp(p,points[(i+1)%n],f)
        entry.append(a);exit.append(b)
        delta=orient(a,p,b)/6
        if f:
            tri=[a,p,b]
            for j,(x,y) in enumerate(sides):
                if j not in ((i-1)%n,i):
                    require(not any(intersects(u,v,x,y) for u,v in edges(tri))
                            and not in_triangle(x,tri) and not in_triangle(y,tri),
                            "corner neighborhood touches nonincident edge")
            require(not any(triangle_overlap(tri,old) for old in triangles.values()),
                    "overlapping corner neighborhoods")
            triangles[i]=tri
        removed+=delta
        corners.append({"vertex_index":i,"kind":"rounded" if f else "sharp",
                        "entry_grid_rational":rat_point(a),"exit_grid_rational":rat_point(b),
                        "signed_area_reduction_grid_rational":rat(delta)})
    before=signed_area(points);after=before-removed
    require(after>0,"nonpositive smoothed area")
    commands=[]
    def emit(op,*pts):
        commands.append({"op":op,"args":[float(Fraction(v)/GRID) for p in pts for v in p]})
    emit("moveTo",entry[0])
    for i,p in enumerate(points):
        if i:
            emit("lineTo",entry[i])
        if trim_sixteenths[i]:
            emit("quadraticCurveTo",p,exit[i])
    emit("closePath")
    # At least half of each edge survives. Curves lie in disjoint corner
    # triangles, with nonzero endpoint derivatives parallel to adjacent edges.
    return {"schema":TARGET,"grid":GRID,"corners":corners,
            "program":{"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
                       "commands":commands},"fill_rule":"nonzero",
            "source_area_grid_rational":rat(before),"result_area_grid_rational":rat(after),
            "signed_area_reduction_grid_rational":rat(removed),
            "rounded_count":len(triangles),"sharp_count":n-len(triangles),
            "continuity":"G1_at_rounded_joins_only",
            "scope":"simple_clockwise_polygon_disjoint_corner_triangles_no_general_spline"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    raw,sharp=LAYOUTS[family]
    sx,sy=g.randint(3500,6500),g.randint(3500,6500)
    x,y=g.randint(80000,180000),g.randint(80000,180000)
    points=[[x+sx*u,y+sy*v] for u,v in raw]
    trims=[0 if i in sharp else g.randint(1,3) for i in range(len(points))]
    src={"operation":"smooth_selected_corners","grid":GRID,
         "vertices_grid":points,"trim_sixteenths":trims}
    target=construct(points,trims)
    require(target["sharp_count"]==len(sharp),"sharp feature mismatch")
    metrics={"family":family,"vertices":len(points),"rounded_count":target["rounded_count"],
             "sharp_count":target["sharp_count"],"result_area_grid_rational":target["result_area_grid_rational"]}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-smooth-contour-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate smooth-contour or input")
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
            require(row["sample_id"] not in seen,"duplicate smooth-contour")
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
        p.exit(2,f"smooth-contour corpus rejected: {e}\n")

if __name__=="__main__":
    main()
