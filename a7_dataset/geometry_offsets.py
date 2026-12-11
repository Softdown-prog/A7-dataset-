"""Exact regularized square-kernel offsets of orthogonal regions, no raster."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical, digest, require, FLAGS, SPLITS
from . import foundation_geometry as foundation
from . import geometry_union_contours as union

SCHEMA="A7_OFFSET_CORPUS_V1"
ROW="A7_OFFSET_SAMPLE_V1"
REQUEST="A7_OFFSET_REQUEST_V1"
TARGET="A7_ORTHOGONAL_OFFSET_V1"
GRID=union.GRID

def frame(n,a,b):
    return [(0,0,n,a),(0,b,n,n),(0,a,a,b),(b,a,n,b)]

# Each layout: operation, operand rectangles, radius in reference units,
# expected number of outer rings and holes after the operation.
LAYOUTS={
    "grow_rectangle":("expand",[(0,0,12,8)],2,1,0),
    "shrink_rectangle":("contract",[(0,0,12,8)],2,1,0),
    "grow_elbow":("expand",[(0,0,4,12),(4,8,12,12)],1,1,0),
    "shrink_cross":("contract",[(4,0,8,12),(0,4,12,8)],1,1,0),
    "join_islands":("expand",[(0,0,5,6),(7,0,12,6)],2,1,0),
    "split_neck":("contract",[(0,0,5,8),(5,3,11,5),(11,0,16,8)],2,2,0),
    "vanish":("contract",[(0,0,3,5)],2,0,0),
    "fill_hole":("expand",frame(12,5,7),2,1,0),
    "enlarge_hole":("contract",frame(14,4,10),1,1,1),
    "shrink_hole":("expand",frame(14,4,10),1,1,1),
}
FAMILIES=tuple(LAYOUTS)

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid offset request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def partition(rects):
    """Coordinate-compressed occupancy including the bounded canvas."""
    xs=sorted({0,GRID}|{v for x,y,X,Y in rects for v in (x,X)})
    ys=sorted({0,GRID}|{v for x,y,X,Y in rects for v in (y,Y)})
    xi={x:i for i,x in enumerate(xs)};yi={y:i for i,y in enumerate(ys)}
    cells=set()
    for x,y,X,Y in rects:
        cells.update((i,j) for i in range(xi[x],xi[X]) for j in range(yi[y],yi[Y]))
    return xs,ys,cells

def all_cells(xs,ys):
    return {(i,j) for i in range(len(xs)-1) for j in range(len(ys)-1)}

def grow(rect,r):
    x,y,X,Y=rect
    return (max(0,x-r),max(0,y-r),min(GRID,X+r),min(GRID,Y+r))

def trace(xs,ys,cells):
    """Directed boundary cycles of regular cells; reject point-only pinches."""
    following={};incoming={}
    area=0
    for i,j in sorted(cells):
        x,X=xs[i],xs[i+1];y,Y=ys[j],ys[j+1]
        area+=(X-x)*(Y-y)
        sides=(((i,j-1),(x,y),(X,y)),((i+1,j),(X,y),(X,Y)),
               ((i,j+1),(X,Y),(x,Y)),((i-1,j),(x,Y),(x,y)))
        for neighbor,a,b in sides:
            if neighbor in cells:
                continue
            require(a not in following and b not in incoming,"point-pinched offset unsupported")
            following[a]=b;incoming[b]=a
    require(set(following)==set(incoming),"open offset boundary")
    rings=[]
    while following:
        start=min(following);p=start;ring=[]
        while True:
            require(p in following,"invalid offset cycle")
            ring.append(p);p=following.pop(p)
            if p==start:
                break
        require(len(set(ring))==len(ring),"repeated boundary vertex")
        rings.append(union.simplify(ring))
    rings.sort(key=lambda ring:(union.signed_twice_area(ring)<0,ring))
    require(sum(union.signed_twice_area(r) for r in rings)==2*area,"offset area mismatch")
    records=[];commands=[]
    for ring in rings:
        signed=union.signed_twice_area(ring)
        perimeter=sum(abs(x-X)+abs(y-Y) for (x,y),(X,Y) in zip(ring,ring[1:]+ring[:1]))
        records.append({"role":"outer" if signed>0 else "hole",
                        "points_grid":[list(p) for p in ring],
                        "signed_twice_area_grid":signed,"perimeter_grid":perimeter})
        commands.append({"op":"moveTo","args":[v/GRID for v in ring[0]]})
        commands.extend({"op":"lineTo","args":[v/GRID for v in p]} for p in ring[1:])
        commands.append({"op":"closePath","args":[]})
    return {"rings":records,"area_grid_squared":area,
            "outer_count":sum(r["role"]=="outer" for r in records),
            "hole_count":sum(r["role"]=="hole" for r in records),
            "program":{"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
                       "commands":commands},"fill_rule":"nonzero"}

def construct(rectangles,operation,radius):
    """Minkowski sum/erosion by [-radius,radius]^2, regularized to area.

    Expansion distributes over union. For contraction, expand the
    complement, including outside the canvas, then complement again.
    Zero-area remnants are discarded. Expansion outside canvas is rejected.
    """
    require(operation in ("expand","contract") and type(radius) is int and 1<=radius<=100,
            "invalid offset operation or radius")
    source=union.construct(rectangles)
    if operation=="expand":
        require(all(radius<=x and radius<=y and X<=GRID-radius and Y<=GRID-radius
                    for x,y,X,Y in rectangles),"expansion outside canvas")
        xs,ys,cells=partition([grow(rect,radius) for rect in rectangles])
    else:
        sx,sy,inside=partition(rectangles)
        complement=all_cells(sx,sy)-inside
        blocked=[grow((sx[i],sy[j],sx[i+1],sy[j+1]),radius)
                 for i,j in sorted(complement)]
        # The original region is bounded; outside is empty even if an
        # operand covers the entire canvas. These strips encode that rule.
        d=radius
        blocked.extend(((0,0,d,GRID),(GRID-d,0,GRID,GRID),
                        (0,0,GRID,d),(0,GRID-d,GRID,GRID)))
        xs,ys,excluded=partition(blocked)
        cells=all_cells(xs,ys)-excluded
    result=trace(xs,ys,cells)
    before=source["area_grid_squared"];after=result["area_grid_squared"]
    require(after>=before if operation=="expand" else after<=before,"offset area direction")
    return {"schema":TARGET,"grid":GRID,"metric":"chebyshev_linf",
            "kernel":"axis_aligned_square","radius_grid":radius,
            "source_area_grid_squared":before,"area_delta_grid_squared":after-before,
            "source_outer_count":source["outer_count"],"source_hole_count":source["hole_count"],
            **result,"scope":"exact_regularized_orthogonal_offset_no_curves_or_point_pinches"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    op,raw,units,outer,holes=LAYOUTS[family]
    s=g.randint(12,24);x=g.randint(85,250);y=g.randint(85,250)
    radius=units*s+g.randint(-3,3)
    rects=sorted([x+s*a,y+s*b,x+s*c,y+s*d] for a,b,c,d in raw)
    src={"operation":op,"grid":GRID,"radius_grid":radius,"rectangles_grid":rects}
    target=construct(rects,op,radius)
    require((target["outer_count"],target["hole_count"])==(outer,holes),"offset topology mismatch")
    metrics={"family":family,"operands":len(rects),"outer_count":outer,"hole_count":holes,
             "area_grid_squared":target["area_grid_squared"],"area_delta_grid_squared":target["area_delta_grid_squared"]}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-offset-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate offset or input")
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
            require(row["sample_id"] not in seen,"duplicate offset")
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
        p.exit(2,f"offset corpus rejected: {e}\n")

if __name__=="__main__":
    main()
