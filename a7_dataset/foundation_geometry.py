"""Original geometry lessons in normalized Canvas 2D coordinates; no raster I/O."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile

SCHEMA="A7_FOUNDATION_CORPUS_V1"
ROW="A7_FOUNDATION_SAMPLE_V1"
PROGRAM="A7_CANVAS_GEOMETRY_V1"
REQUEST="A7_FOUNDATION_REQUEST_V1"
FAMILIES=("point","segment","polyline","quadratic","cubic","circle","ellipse",
          "rectangle","triangle","regular_polygon")
SPLITS=("train","validation")
FLAGS={"art_approved":False,"training_approved":False}
TAU=2*math.pi

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def digest(b):
    return hashlib.sha256(b).hexdigest()

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def point(x,y):
    return [round(x,8),round(y,8)]

def distance(a,b):
    return math.hypot(a[0]-b[0],a[1]-b[1])

def area(pts):
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(pts,pts[1:]+pts[:1])))/2

def config(spec):
    require(isinstance(spec,dict) and set(spec)=={"schema","train_seeds","validation_seeds","per_family_per_seed"}
            and spec["schema"]==REQUEST,"invalid request")
    for k in ("train_seeds","validation_seeds"):
        s=spec[k]
        require(isinstance(s,list) and s and all(type(x) is int for x in s)
                and len(s)==len(set(s)),"invalid seed groups")
    require(not set(spec["train_seeds"])&set(spec["validation_seeds"]),"seed leakage")
    require(type(spec["per_family_per_seed"]) is int and spec["per_family_per_seed"]>0,
            "invalid count")
    return spec

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    seed=int(digest(canonical([SCHEMA,family,group,index]))[:16],16)
    g=random.Random(seed)
    cx,cy=g.uniform(.39,.61),g.uniform(.39,.61)
    r=g.uniform(.16,.29)
    angle=g.uniform(-math.pi,math.pi)
    ops=[]; metrics={}; facts={}
    def emit(op,*args):
        ops.append({"op":op,"args":list(args)})
    def polar(t,radius=r):
        return point(cx+radius*math.cos(t),cy+radius*math.sin(t))
    def path(pts,closed=False):
        emit("moveTo",*pts[0])
        for p in pts[1:]:
            emit("lineTo",*p)
        if closed:
            emit("closePath")
    if family=="point":
        p=point(g.uniform(.1,.9),g.uniform(.1,.9))
        emit("moveTo",*p)
        metrics={"position":p}
        facts={"dimension":0,"visible_without_marker":False}
    elif family=="segment":
        a,b=polar(angle),polar(angle+math.pi)
        path([a,b])
        metrics={"length":distance(a,b),"midpoint":point((a[0]+b[0])/2,(a[1]+b[1])/2)}
        facts={"vertices":2,"closed":False}
    elif family=="polyline":
        n=g.randint(3,6)
        pts=[point(cx-r+2*r*i/(n-1),cy+g.uniform(-r,r)) for i in range(n)]
        path(pts)
        metrics={"length":sum(distance(a,b) for a,b in zip(pts,pts[1:]))}
        facts={"vertices":n,"closed":False,"monotone_x":True}
    elif family in ("quadratic","cubic"):
        a=point(cx-r,cy);b=point(cx+r,cy)
        c1=point(cx-r*.4,cy+g.choice((-1,1))*r*g.uniform(.4,1))
        emit("moveTo",*a)
        if family=="quadratic":
            emit("quadraticCurveTo",*c1,*b)
            pts=[a,c1,b]
        else:
            c2=point(cx+r*.4,cy+g.choice((-1,1))*r*g.uniform(.4,1))
            emit("bezierCurveTo",*c1,*c2,*b)
            pts=[a,c1,c2,b]
        weights=(.25,.5,.25) if len(pts)==3 else (.125,.375,.375,.125)
        metrics={"midpoint_t_0_5":point(*(sum(w*p[j] for w,p in zip(weights,pts)) for j in (0,1))),
                 "chord_length":distance(a,b),
                 "start_tangent":point((len(pts)-1)*(pts[1][0]-a[0]),(len(pts)-1)*(pts[1][1]-a[1])),
                 "end_tangent":point((len(pts)-1)*(b[0]-pts[-2][0]),(len(pts)-1)*(b[1]-pts[-2][1]))}
        facts={"degree":len(pts)-1,"closed":False}
    elif family=="circle":
        cx,cy=point(cx,cy);r=round(r,8)
        emit("arc",cx,cy,r,0,TAU,False);emit("closePath")
        metrics={"area":math.pi*r*r,"perimeter":TAU*r,"diameter":2*r}
        facts={"closed":True,"equal_radii":True}
    elif family=="ellipse":
        cx,cy=point(cx,cy);rx=round(r,8);ry=round(r*g.uniform(.35,.83),8)
        angle=round(angle,8)
        emit("ellipse",cx,cy,rx,ry,angle,0,TAU,False);emit("closePath")
        metrics={"area":math.pi*rx*ry,"axis_ratio":ry/rx,
                 "extent_x":math.hypot(rx*math.cos(angle),ry*math.sin(angle)),
                 "extent_y":math.hypot(rx*math.sin(angle),ry*math.cos(angle))}
        facts={"closed":True,"equal_radii":False}
    elif family=="rectangle":
        w,h=round(r*2,8),round(r*g.uniform(.65,1.8),8)
        x,y=point(cx-w/2,cy-h/2)
        emit("rect",x,y,w,h)
        metrics={"area":w*h,"perimeter":2*(w+h),"diagonal":math.hypot(w,h)}
        facts={"closed":True,"vertices":4,"right_angles":4}
    else:
        n=3 if family=="triangle" else g.randint(5,10)
        if family=="triangle":
            pts=[polar(angle+i*TAU/3,r*g.uniform(.68,1)) for i in range(n)]
        else:
            pts=[polar(angle+i*TAU/n) for i in range(n)]
        path(pts,True)
        metrics={"area":area(pts),"perimeter":sum(distance(a,b) for a,b in zip(pts,pts[1:]+pts[:1]))}
        facts={"closed":True,"vertices":n,"convex":True}
    program={"schema":PROGRAM,"coordinates":"normalized_xy_y_down","commands":ops}
    validate_program(family,program)
    # Metrics are auxiliary targets, not geometry conditioning or seed shortcuts.
    return {"schema":ROW,"sample_id":digest(canonical(program)),
            "input":{"family":family,"coordinate_system":"normalized_xy_y_down"},
            "target":program,"properties":facts,"measurements":metrics,
            "provenance":{"source":"original_analytic_formula","seed_group":group,"index":index},
            **FLAGS}

def validate_program(family,p):
    require(family in FAMILIES and p["schema"]==PROGRAM
            and p["coordinates"]=="normalized_xy_y_down","invalid program")
    cmds=p["commands"]
    names=[c["op"] for c in cmds]
    exact={"point":["moveTo"],"segment":["moveTo","lineTo"],
           "quadratic":["moveTo","quadraticCurveTo"],"cubic":["moveTo","bezierCurveTo"],
           "circle":["arc","closePath"],"ellipse":["ellipse","closePath"],
           "rectangle":["rect"]}
    if family in exact:
        require(names==exact[family],"invalid command sequence")
    else:
        closed=family!="polyline"
        core=names[:-1] if closed else names
        require((not closed or names[-1]=="closePath") and core[0]=="moveTo"
                and all(n=="lineTo" for n in core[1:]),"invalid path")
        require((3<=len(core)<=6 if family=="polyline" else len(core)==3 if family=="triangle"
                 else 5<=len(core)<=10),"invalid vertex count")
    arity={"moveTo":2,"lineTo":2,"quadraticCurveTo":4,"bezierCurveTo":6,
           "arc":6,"ellipse":8,"rect":4,"closePath":0}
    def bounded(x,y):
        return .01<=x<=.99 and .01<=y<=.99
    points=[]
    for c in cmds:
        op,a=c["op"],c["args"]
        require(set(c)=={"op","args"} and len(a)==arity[op],"invalid command arity")
        for i,v in enumerate(a):
            if op in ("arc","ellipse") and i==len(a)-1:
                require(type(v) is bool and v is False,"invalid winding")
            else:
                require(type(v) in (int,float) and math.isfinite(v),"invalid numeric coordinate")
        if op in ("moveTo","lineTo","quadraticCurveTo","bezierCurveTo"):
            require(all(bounded(x,y) for x,y in zip(a[::2],a[1::2])),"control point outside canvas")
            if op in ("moveTo","lineTo"):
                points.append(a)
        elif op in ("arc","ellipse"):
            x,y=a[:2];rx=a[2];ry=rx if op=="arc" else a[3]
            require(rx>0 and ry>0 and bounded(x-max(rx,ry),y-max(rx,ry))
                    and bounded(x+max(rx,ry),y+max(rx,ry)),"invalid curved support")
            require(a[-3]==0 and a[-2]==TAU,"expected full curve")
        elif op=="rect":
            x,y,w,h=a
            require(w>0 and h>0 and bounded(x,y) and bounded(x+w,y+h),"invalid rectangle")
    require(all(distance(a,b)>1e-5 for a,b in zip(points,points[1:])),"degenerate segment")
    if family in ("triangle","regular_polygon"):
        require(area(points)>.001,"degenerate polygon")
        turns=[]
        for a,b,c in zip(points,points[1:]+points[:1],points[2:]+points[:2]):
            turns.append((b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0]))
        require(all(t>0 for t in turns) or all(t<0 for t in turns),"nonconvex polygon")
    return p

def rows(spec,split):
    for group in spec[split+"_seeds"]:
        for family in FAMILIES:
            for index in range(spec["per_family_per_seed"]):
                yield {**make(family,group,index),"split":split}

def build(spec,output):
    spec=config(spec);output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-foundation-",dir=output.parent))
    seen=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"]
                    require(key not in seen,"duplicate geometry across splits")
                    seen.add(key);n+=1
                    raw=canonical(row)+b"\n";f.write(raw);h.update(raw)
            parts[split]={"path":split+".jsonl","count":n,"sha256":h.hexdigest(),
                          "per_family":len(spec[split+"_seeds"])*spec["per_family_per_seed"]}
        report={"schema":SCHEMA,"request":spec,"request_sha256":digest(canonical(spec)),
                "families":list(FAMILIES),"splits":parts,"count":len(seen),
                "protocol":"seed_group_in_domain","rgb_rendered":False,"png_written":False,
                "official_test_accessed":False,"exact_program_duplicates_checked":True,**FLAGS}
        (stage/"corpus.json").write_bytes(canonical(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def verify(root,split):
    require(split in SPLITS,"unsupported split")
    root=Path(root).resolve()
    def safe(name):
        p=root/name
        require(not p.is_symlink() and p.resolve().is_relative_to(root),"unsafe manifest")
        return p
    r=json.loads(safe("corpus.json").read_bytes())
    spec=config(r["request"])
    require(r["schema"]==SCHEMA and r["request_sha256"]==digest(canonical(spec))
            and r["families"]==list(FAMILIES) and set(r["splits"])==set(SPLITS)
            and all(r.get(k) is v for k,v in {**FLAGS,"rgb_rendered":False,"png_written":False,
                "official_test_accessed":False,"exact_program_duplicates_checked":True}.items()),"invalid corpus")
    m=r["splits"][split];n=0;h=hashlib.sha256();expected=iter(rows(spec,split));seen=set()
    require(m["path"]==split+".jsonl","invalid split path")
    with safe(m["path"]).open("rb") as f:
        for raw in f:
            row=next(expected,None)
            require(row is not None and raw==canonical(row)+b"\n","row mismatch")
            require(row["sample_id"] not in seen,"duplicate program")
            seen.add(row["sample_id"]);n+=1;h.update(raw)
    require(next(expected,None) is None and n==m["count"]
            and h.hexdigest()==m["sha256"],"manifest mismatch")
    return {"split":split,"count":n,"sha256":h.hexdigest(),"other_manifest_read":False,**FLAGS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build");b.add_argument("--request",type=Path,required=True);b.add_argument("--output",required=True)
    v=sub.add_parser("verify");v.add_argument("--corpus",required=True);v.add_argument("--split",choices=SPLITS,required=True)
    a=p.parse_args()
    try:
        r=build(json.loads(a.request.read_bytes()),a.output) if a.command=="build" else verify(a.corpus,a.split)
        print(json.dumps(r))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        p.exit(2,f"foundation rejected: {exc}\n")

if __name__=="__main__":
    main()
