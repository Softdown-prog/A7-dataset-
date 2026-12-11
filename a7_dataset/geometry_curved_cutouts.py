"""Original exact-area curved cutouts of a rectangular region."""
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

SCHEMA="A7_CURVED_CUTOUT_CORPUS_V1"
ROW="A7_CURVED_CUTOUT_SAMPLE_V1"
REQUEST="A7_CURVED_CUTOUT_REQUEST_V1"
TARGET="A7_CURVED_CUTOUT_REGION_V1"
GRID=1000000

# Each cutter specification: placement, degree, asymmetric interior controls.
LAYOUTS={
    "quadratic_hole":(("hole",2,False),),
    "cubic_hole":(("hole",3,False),),
    "asymmetric_hole":(("hole",3,True),),
    "paired_holes":(("hole",2,False),("hole",3,True)),
    "triple_holes":(("hole",2,False),("hole",3,False),("hole",2,False)),
    "top_quadratic_notch":(("top",2,False),),
    "bottom_cubic_notch":(("bottom",3,True),),
    "paired_top_notches":(("top",2,False),("top",3,True)),
    "opposed_notches":(("top",3,False),("bottom",2,False)),
    "mixed_holes_notches":(("hole",3,True),("top",2,False),("bottom",3,True)),
}
FAMILIES=tuple(LAYOUTS)

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid curved cutout request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def integer(v):
    return type(v) is int and 0<=v<=GRID

def rational(v):
    v=Fraction(v)
    return [v.numerator,v.denominator]

def classify(cutter,host):
    """Prove a positive lens between two shared-affine-x Bezier graphs.

    All internal Bernstein thickness coefficients must be strictly positive.
    Strict control-hull bounds prove separation from non-attached host edges.
    """
    require(isinstance(cutter,dict) and set(cutter)=={"upper","lower"},"invalid cutter")
    a,b=cutter["upper"],cutter["lower"]
    require(isinstance(a,list) and isinstance(b,list) and len(a)==len(b) and len(a) in (3,4),
            "unsupported degree")
    require(all(isinstance(p,list) and len(p)==2 and all(integer(v) for v in p)
                for points in (a,b) for p in points),"invalid control points")
    n=len(a)-1;step=a[1][0]-a[0][0]
    require(step>0 and all(p[0]==q[0]==a[0][0]+i*step for i,(p,q) in enumerate(zip(a,b))),
            "shared increasing affine x required")
    require(a[0]==b[0] and a[-1]==b[-1] and all(a[i][1]<b[i][1] for i in range(1,n)),
            "positive interior lens thickness required")
    x,y,X,Y=host
    require(x<a[0][0]<a[-1][0]<X,"cutter must avoid vertical host edges")
    ay=[p[1] for p in a];by=[p[1] for p in b]
    if all(y<v<Y for v in ay+by):
        kind="hole"
    elif all(v==y for v in ay) and all(y<v<Y for v in by[1:-1]):
        kind="top"
    elif all(v==Y for v in by) and all(y<v<Y for v in ay[1:-1]):
        kind="bottom"
    else:
        raise ValueError("unsupported boundary contact")
    # Integral of each degree-n Bernstein basis over [0,1] = 1/(n+1).
    removed=Fraction((a[-1][0]-a[0][0])*sum(v-u for u,v in zip(ay,by)),n+1)
    require(removed>0,"nonpositive cutter area")
    return kind,removed

def construct(host,cutters):
    """Regularized rectangle minus disjoint curved lenses/edge notches.

    Cutter x intervals must be strictly separated, even for opposite edges.
    No pairwise intersection solver or flattening approximation is needed.
    """
    require(isinstance(host,list) and len(host)==4 and all(integer(v) for v in host),
            "invalid host rectangle")
    x,y,X,Y=host
    require(x<X and y<Y,"degenerate host")
    require(isinstance(cutters,list) and 1<=len(cutters)<=8,"invalid cutter count")
    entries=[]
    for c in cutters:
        kind,removed=classify(c,host)
        entries.append((c["upper"][0][0],c["upper"][-1][0],kind,removed,c))
    entries.sort(key=lambda e:(e[0],e[1]))
    require(all(a[1]<b[0] for a,b in zip(entries,entries[1:])),"cutter x intervals must be disjoint")
    commands=[];rings=[]
    def emit(op,pts=()):
        commands.append({"op":op,"args":[v/GRID for p in pts for v in p]})
    def curve(points):
        emit("quadraticCurveTo" if len(points)==3 else "bezierCurveTo",points[1:])
    def line(p):
        emit("lineTo",[p])
    emit("moveTo",[[x,y]])
    for _,_,kind,_,c in entries:
        if kind=="top":
            line(c["lower"][0]);curve(c["lower"])
    line([X,y]);line([X,Y])
    for _,_,kind,_,c in reversed(entries):
        if kind=="bottom":
            pts=list(reversed(c["upper"]))
            line(pts[0]);curve(pts)
    line([x,Y]);emit("closePath")
    host_area=Fraction((X-x)*(Y-y))
    outer_area=host_area-sum((area for _,_,kind,area,_ in entries if kind!="hole"),Fraction(0))
    require(outer_area>0,"empty outer region")
    rings.append({"role":"outer","signed_area_grid_rational":rational(outer_area),
                  "command_start":0,"command_count":len(commands)})
    removed_records=[]
    for left,right,kind,area,c in entries:
        removed_records.append({"x_interval_grid":[left,right],"kind":kind,"degree":len(c["upper"])-1,
                                "removed_area_grid_rational":rational(area)})
        if kind=="hole":
            start=len(commands)
            # Outer traverses top left->right; holes have opposite orientation.
            emit("moveTo",[c["lower"][0]])
            curve(c["lower"]);curve(list(reversed(c["upper"])))
            emit("closePath")
            rings.append({"role":"hole","signed_area_grid_rational":rational(-area),
                          "command_start":start,"command_count":len(commands)-start})
    total_removed=sum((e[3] for e in entries),Fraction(0))
    remaining=host_area-total_removed
    require(remaining>0 and sum(Fraction(*r["signed_area_grid_rational"]) for r in rings)==remaining,
            "invalid area balance")
    return {"schema":TARGET,"grid":GRID,"fill_rule":"nonzero","rings":rings,
            "program":{"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down","commands":commands},
            "host_area_grid_rational":rational(host_area),"removed_area_grid_rational":rational(total_removed),
            "remaining_area_grid_rational":rational(remaining),"cutouts":removed_records,
            "outer_count":1,"hole_count":len(rings)-1,
            "notch_count":sum(e[2]!="hole" for e in entries),
            "scope":"rectangle_minus_disjoint_affine_x_bezier_lenses_no_general_boolean"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    x,y=g.randint(80000,140000),g.randint(80000,140000)
    w,h=g.randint(620000,740000),g.randint(500000,680000)
    host=[x,y,x+w,y+h]
    layout=LAYOUTS[family];count=len(layout);slot=w//count;cutters=[]
    for i,(kind,n,asymmetric) in enumerate(layout):
        left=x+i*slot+g.randint(slot//12,slot//6)
        step=g.randint(slot//(3*n),slot//(2*n))
        mid=y+g.randint(h*4//10,h*6//10) if kind=="hole" else y if kind=="top" else y+h
        end=mid+g.randint(-h//20,h//20) if kind=="hole" and asymmetric else mid
        d1=g.randint(h//12,h//5);d2=g.randint(h//12,h//5)
        a=[];b=[]
        for j in range(n+1):
            px=left+j*step
            if j in (0,n):
                py=mid if j==0 else end
                a.append([px,py]);b.append([px,py]);continue
            center=mid+(end-mid)*j//n
            top_depth=d1 if not asymmetric or j==1 else d1//2
            bottom_depth=d2 if not asymmetric or j==1 else min(h//4,2*d2)
            a.append([px,center if kind=="top" else center-top_depth])
            b.append([px,center if kind=="bottom" else center+bottom_depth])
        cutters.append({"upper":a,"lower":b})
    src={"operation":"subtract_curved_cutouts","grid":GRID,"host_rect_grid":host,"cutters_grid":cutters}
    target=construct(host,cutters)
    require(target["hole_count"]==sum(k=="hole" for k,_,_ in layout)
            and target["notch_count"]==sum(k!="hole" for k,_,_ in layout),"cutout topology mismatch")
    metrics={"family":family,"hole_count":target["hole_count"],"notch_count":target["notch_count"],
             "cutout_count":len(cutters),"remaining_area_grid_rational":target["remaining_area_grid_rational"]}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-curved-cutout-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate curved-cutout or input")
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
            require(row["sample_id"] not in seen,"duplicate curved-cutout")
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
        p.exit(2,f"curved-cutout corpus rejected: {e}\n")

if __name__=="__main__":
    main()
