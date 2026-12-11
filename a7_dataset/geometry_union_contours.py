"""Exact orthogonal region union, with explicit oriented Canvas contour rings."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical, digest, require, FLAGS, SPLITS
from . import foundation_geometry as foundation

SCHEMA="A7_UNION_CONTOUR_CORPUS_V1"
ROW="A7_UNION_CONTOUR_SAMPLE_V1"
REQUEST="A7_UNION_CONTOUR_REQUEST_V1"
TARGET="A7_ORTHOGONAL_UNION_V1"
GRID=1000
# Original reference layouts; each rectangle uses integer knot indices.
# Expected number of outer contours and holes, respectively.
LAYOUTS={
    "elbow": ([(0,0,2,6),(2,4,6,6)],1,0),
    "tee": ([(0,0,6,2),(2,2,4,6)],1,0),
    "cross": ([(2,0,4,6),(0,2,6,4)],1,0),
    "staircase": ([(0,4,2,6),(2,2,4,6),(4,0,6,6)],1,0),
    "open_frame": ([(0,0,2,6),(4,0,6,6),(2,4,4,6)],1,0),
    "closed_frame": ([(0,0,6,1),(0,5,6,6),(0,1,1,5),(5,1,6,5)],1,1),
    "double_window": ([(0,0,8,1),(0,5,8,6),(0,1,1,5),(3,1,5,5),(7,1,8,5)],1,2),
    "islands": ([(0,0,2,2),(4,3,6,6)],2,0),
    "overlapping": ([(0,0,4,4),(2,2,6,6)],1,0),
    "contained": ([(0,0,6,6),(2,2,4,4)],1,0),
}
FAMILIES=tuple(LAYOUTS)

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid union request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def signed_twice_area(ring):
    return sum(x*Y-X*y for (x,y),(X,Y) in zip(ring,ring[1:]+ring[:1]))

def simplify(ring):
    # Remove intermediate collinear points, preserving the cyclic turn sequence.
    turns=[]
    for a,b,c in zip(ring[-1:]+ring[:-1],ring,ring[1:]+ring[:1]):
        if (b[0]-a[0])*(c[1]-b[1]) != (b[1]-a[1])*(c[0]-b[0]):
            turns.append(b)
    require(len(turns)>=4 and signed_twice_area(turns)!=0,"invalid simplified contour")
    i=min(range(len(turns)),key=turns.__getitem__)
    return turns[i:]+turns[:i]

def construct(rectangles):
    """Union of <=32 axis-aligned integer rectangles. Reject point-pinches.

    Occupied cells are induced by operand coordinates, not a pixel raster.
    Cancel oppositely oriented interior edges; trace each remaining cycle.
    With y down, positive signed area is clockwise (outer); negative is a hole.
    """
    require(isinstance(rectangles,list) and 1<=len(rectangles)<=32,"invalid operand count")
    for rect in rectangles:
        require(isinstance(rect,(list,tuple)) and len(rect)==4 and
                all(type(v) is int and 0<=v<=GRID for v in rect),"invalid rectangle")
        x,y,X,Y=rect
        require(x<X and y<Y,"degenerate rectangle")
    xs=sorted({v for x,y,X,Y in rectangles for v in (x,X)})
    ys=sorted({v for x,y,X,Y in rectangles for v in (y,Y)})
    xi={x:i for i,x in enumerate(xs)}
    yi={y:i for i,y in enumerate(ys)}
    occupied=set()
    for x,y,X,Y in rectangles:
        occupied.update((i,j) for i in range(xi[x],xi[X]) for j in range(yi[y],yi[Y]))
    edges=set()
    cell_area=0
    for i,j in sorted(occupied):
        x,X=xs[i],xs[i+1];y,Y=ys[j],ys[j+1]
        cell_area+=(X-x)*(Y-y)
        corners=[(x,y),(X,y),(X,Y),(x,Y)]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            if (b,a) in edges:
                edges.remove((b,a))
            else:
                edges.add((a,b))
    following={};incoming={}
    for a,b in sorted(edges):
        require(a not in following and b not in incoming,"point-pinched boundary unsupported")
        following[a]=b;incoming[b]=a
    require(set(following)==set(incoming),"open boundary")
    rings=[]
    while following:
        start=min(following);p=start;ring=[]
        while True:
            require(p in following,"invalid contour cycle")
            ring.append(p);p=following.pop(p)
            if p==start:
                break
        require(len(set(ring))==len(ring),"repeated contour vertex")
        rings.append(simplify(ring))
    rings.sort(key=lambda ring:(signed_twice_area(ring)<0,ring))
    require(sum(signed_twice_area(ring) for ring in rings)==2*cell_area,"union area mismatch")
    commands=[];records=[]
    for ring in rings:
        signed=signed_twice_area(ring)
        perimeter=sum(abs(x-X)+abs(y-Y) for (x,y),(X,Y) in zip(ring,ring[1:]+ring[:1]))
        records.append({"role":"outer" if signed>0 else "hole",
                        "points_grid":[list(p) for p in ring],
                        "signed_twice_area_grid":signed,"perimeter_grid":perimeter})
        commands.append({"op":"moveTo","args":[v/GRID for v in ring[0]]})
        commands.extend({"op":"lineTo","args":[v/GRID for v in p]} for p in ring[1:])
        commands.append({"op":"closePath","args":[]})
    return {"schema":TARGET,"grid":GRID,"rings":records,
            "program":{"schema":"A7_CANVAS_GEOMETRY_V1",
                       "coordinates":"normalized_xy_y_down","commands":commands},
            "fill_rule":"nonzero","area_grid_squared":cell_area,
            "outer_count":sum(r["role"]=="outer" for r in records),
            "hole_count":sum(r["role"]=="hole" for r in records),
            "scope":"exact_orthogonal_union_no_point_pinches_or_curves"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    def knots():
        a=[g.randint(100,180)]
        for _ in range(8):
            a.append(a[-1]+g.randint(35,85))
        return a
    xs,ys=knots(),knots()
    raw,outer,holes=LAYOUTS[family]
    rects=sorted([xs[x],ys[y],xs[X],ys[Y]] for x,y,X,Y in raw)
    src={"operation":"union_orthogonal_contours","grid":GRID,"rectangles_grid":rects}
    target=construct(rects)
    require((target["outer_count"],target["hole_count"])==(outer,holes),"layout topology mismatch")
    metrics={"family":family,"operands":len(rects),"outer_count":outer,"hole_count":holes,
             "area_grid_squared":target["area_grid_squared"],
             "boundary_vertices":sum(len(r["points_grid"]) for r in target["rings"])}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-union-contour-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate union-contour or input")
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
            require(row["sample_id"] not in seen,"duplicate union-contour")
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
        p.exit(2,f"union-contour corpus rejected: {e}\n")

if __name__=="__main__":
    main()
