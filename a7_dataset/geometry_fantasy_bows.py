"""Original decorative fantasy bow icon contours, not mechanical designs."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical, digest, require, FLAGS, SPLITS
from . import foundation_geometry as foundation

SCHEMA="A7_FANTASY_BOW_CORPUS_V1"
ROW="A7_FANTASY_BOW_SAMPLE_V1"
REQUEST="A7_FANTASY_BOW_REQUEST_V1"
TARGET="A7_FANTASY_BOW_ICON_V1"
GRID=1000000
# Reference silhouettes: handle x, shoulder x, upper bend x, tip x,
# stylized ribbon thickness. Abstract units, no physical dimensions.
PROFILES={
    "hunting": [54,25,45,70,13],
    "horn": [49,18,56,32,17],
    "yew": [60,33,50,77,10],
    "bone": [44,13,58,25,20],
    "ember": [52,19,49,59,15],
    "thorn": [46,12,42,67,21],
    "boreal": [62,28,48,45,12],
    "sun": [50,16,37,73,18],
    "moon": [42,10,54,28,14],
    "storm": [55,14,59,40,19],
    "astral": [48,20,40,35,16],
}
FAMILIES=tuple(PROFILES)

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid bow request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def program(commands):
    return {"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
            "commands":[{"op":op,"args":[v/GRID for p in pts for v in p]} for op,pts in commands]}

def reflect(p,cy):
    return [p[0],2*cy-p[1]]

def construct(upper,thickness):
    """Closed ribbon between paired cubic graphs with identical y(t).
    Decorative string stays at tip x and joins only at the tips.
    """
    require(isinstance(upper,list) and len(upper)==4 and
            all(isinstance(p,list) and len(p)==2 and
                all(type(v) is int and 0<=v<=GRID for v in p) for p in upper),
            "invalid upper controls")
    require(type(thickness) is int and 10000<=thickness<=100000 and thickness%2==0,"invalid decorative width")
    cy=upper[0][1]
    step=cy-upper[1][1]
    require(step>0 and all(p[1]==cy-i*step for i,p in enumerate(upper)),
            "affine vertical axis required")
    require(cy+3*step<=GRID,"reflected outline exceeds canvas")
    require(all(p[0]+thickness<=GRID for p in upper),"ribbon exceeds canvas")
    # String is a visual line at x_tip, separate from the ribbon interior.
    # Strictly positive Bernstein coefficients for tip_x - inner_x,
    # except endpoint, prove clearance for the entire open half.
    tip=upper[-1][0]+thickness
    require(all(p[0]<upper[-1][0] for p in upper[:-1]),"string crosses ribbon")
    inner=[[p[0]+thickness,p[1]] for p in upper]
    lower=[reflect(p,cy) for p in upper]
    lower_inner=[reflect(p,cy) for p in inner]
    outline=program([
        ("moveTo",[upper[-1]]),("bezierCurveTo",list(reversed(upper))[1:]),
        ("bezierCurveTo",lower[1:]),("lineTo",[lower_inner[-1]]),
        ("bezierCurveTo",list(reversed(lower_inner))[1:]),
        ("bezierCurveTo",inner[1:]),("closePath",[])])
    # Grip occupies a short central band, explicitly an overlay rather
    # than a physical component. Exact midpoint of both boundaries.
    grip=[upper[0][0]+thickness//2,cy]
    tips=[inner[-1],lower_inner[-1]]
    string=program([("moveTo",[tips[0]]),("lineTo",[tips[1]])])
    return {"schema":TARGET,"grid":GRID,"outline":outline,"string":string,
            "anchors_grid":{"grip":grip,"upper_tip":tips[0],"lower_tip":tips[1]},
            "upper_outer_grid":upper,"upper_inner_grid":inner,
            "lower_outer_grid":lower,"lower_inner_grid":lower_inner,
            "mirror_axis_y_grid":cy,"fill_rule":"nonzero",
            "area_grid_squared":6*step*thickness,
            "scope":"decorative_planar_icon_no_physics_or_real_world_dimensions"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    a,b,c,d,w=PROFILES[family]
    # Keep semantic profile but guarantee that string lies outside all
    # interior ribbon controls. Recurve here is a visual S-bend only.
    d=max(a,b,c,d)+g.randint(8,16)
    scale=g.randint(3500,6000);x=g.randint(80000,160000)
    cy=g.randint(470000,530000);step=g.randint(95000,140000)
    thickness=2*(w*g.randint(1800,2600)//2)
    upper=[[x+scale*v,cy-i*step] for i,v in enumerate((a,b,c,d))]
    src={"operation":"construct_fantasy_bow_icon","grid":GRID,"upper_controls_grid":upper,
         "ribbon_width_grid":thickness}
    target=construct(upper,thickness)
    metrics={"family":family,"area_grid_squared":target["area_grid_squared"],
             "anchors":len(target["anchors_grid"]),"symmetry":"horizontal_axis"}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-fantasy-bow-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate fantasy-bow or input")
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
            require(row["sample_id"] not in seen,"duplicate fantasy-bow")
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
        p.exit(2,f"fantasy-bow corpus rejected: {e}\n")

if __name__=="__main__":
    main()
