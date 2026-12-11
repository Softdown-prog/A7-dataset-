"""Original affine and Bezier relation lessons; no external geometry libraries."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical,digest,require,FLAGS,SPLITS

SCHEMA="A7_TRANSFORM_CORPUS_V1"
ROW="A7_TRANSFORM_SAMPLE_V1"
REQUEST="A7_TRANSFORM_REQUEST_V1"
FAMILIES=("translate","rotate","uniform_scale","anisotropic_scale","reflect",
          "shear","compose","inverse","quadratic_split","cubic_split")
EPS=1e-10

def config(spec):
    require(isinstance(spec,dict) and set(spec)=={"schema","train_seeds","validation_seeds","per_family_per_seed"}
            and spec["schema"]==REQUEST,"invalid transform request")
    for k in ("train_seeds","validation_seeds"):
        s=spec[k]
        require(isinstance(s,list) and s and all(type(x) is int for x in s)
                and len(s)==len(set(s)),"invalid seed groups")
    require(not set(spec["train_seeds"])&set(spec["validation_seeds"]),"seed overlap")
    require(type(spec["per_family_per_seed"]) is int and spec["per_family_per_seed"]>0,"invalid count")
    return spec

# Canvas matrix [a,b,c,d,e,f] maps (x,y) to (ax+cy+e,bx+dy+f).
def apply(m,p):
    a,b,c,d,e,f=m;x,y=p
    return [a*x+c*y+e,b*x+d*y+f]

def det(m):
    return m[0]*m[3]-m[1]*m[2]

def multiply(a,b):
    # Apply b first, then a.
    x,y=apply(a,b[4:])
    return [a[0]*b[0]+a[2]*b[1],a[1]*b[0]+a[3]*b[1],
            a[0]*b[2]+a[2]*b[3],a[1]*b[2]+a[3]*b[3],x,y]

def inverse(m):
    d=det(m)
    require(abs(d)>EPS,"singular transform")
    a,b,c,e=m[:4]
    linear=[e/d,-b/d,-c/d,a/d,0,0]
    x,y=apply(linear,m[4:])
    return [*linear[:4],-x,-y]

def around(linear,p):
    x,y=apply([*linear,0,0],p)
    return [*linear,p[0]-x,p[1]-y]

def rotation(a,p):
    return around([math.cos(a),math.sin(a),-math.sin(a),math.cos(a)],p)

def signed_area(points):
    return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(points,points[1:]+points[:1]))/2

def distance(a,b):
    return math.hypot(a[0]-b[0],a[1]-b[1])

def close(a,b):
    return math.isclose(a,b,abs_tol=EPS,rel_tol=EPS)

def same(a,b):
    return len(a)==len(b) and all(close(x,y) for x,y in zip(a,b))

def lerp(a,b,t):
    return [(1-t)*x+t*y for x,y in zip(a,b)]

def split_curve(points,t):
    require(len(points) in (3,4) and 0<t<1,"invalid Bezier subdivision")
    levels=[points]
    while len(levels[-1])>1:
        last=levels[-1]
        levels.append([lerp(a,b,t) for a,b in zip(last,last[1:])])
    return [l[0] for l in levels],[l[-1] for l in reversed(levels)]

def evaluate(points,t):
    n=len(points)-1
    return [sum(math.comb(n,i)*(1-t)**(n-i)*t**i*p[j] for i,p in enumerate(points))
            for j in (0,1)]

def path(points,closed=False,curve=False):
    ops=[{"op":"moveTo","args":points[0]}]
    if curve:
        ops.append({"op":"quadraticCurveTo" if len(points)==3 else "bezierCurveTo",
                    "args":[v for p in points[1:] for v in p]})
    else:
        ops.extend({"op":"lineTo","args":p} for p in points[1:])
    if closed:
        ops.append({"op":"closePath","args":[]})
    return {"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down","commands":ops}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    pivot=[g.uniform(.43,.57),g.uniform(.43,.57)]
    if family.endswith("_split"):
        degree=2 if family=="quadratic_split" else 3
        points=[[.25+i*.5/degree,g.uniform(.25,.75)] for i in range(degree+1)]
        t=g.uniform(.15,.85)
        left,right=split_curve(points,t)
        source={"operation":family,"control_points":points,"t":t}
        target={"left":path(left,curve=True),"right":path(right,curve=True),
                "left_control_points":left,"right_control_points":right}
        metrics={"join":left[-1],"degree":degree}
        for u in (0,.125,.25,.5,.75,.875,1):
            require(same(evaluate(left,u),evaluate(points,t*u)) and
                    same(evaluate(right,u),evaluate(points,t+(1-t)*u)),"subdivision shape mismatch")
        require(same(left[-1],right[0]),"disconnected curves")
        l=[(left[-1][i]-left[-2][i])*degree/t for i in (0,1)]
        r=[(right[1][i]-right[0][i])*degree/(1-t) for i in (0,1)]
        require(same(l,r),"tangent mismatch")
        metrics["join_derivative"]=l
    else:
        # Convex source polygon of variable vertex count and size. Keep it
        # safely inside canvas under every supported transform.
        n=g.randint(3,7);phase=g.uniform(-math.pi,math.pi)
        rx,ry=g.uniform(.09,.17),g.uniform(.08,.16)
        points=[[pivot[0]+rx*math.cos(phase+i*math.tau/n),
                 pivot[1]+ry*math.sin(phase+i*math.tau/n)] for i in range(n)]
        angle=g.uniform(-2.5,2.5)
        s=g.uniform(.65,1.35)
        if family=="translate":
            dx,dy=g.uniform(-.12,.12),g.uniform(-.12,.12)
            params={"offset":[dx,dy]};m=[1,0,0,1,dx,dy]
        elif family=="rotate":
            params={"angle":angle,"pivot":pivot};m=rotation(angle,pivot)
        elif family=="uniform_scale":
            params={"scale":s,"pivot":pivot};m=around([s,0,0,s],pivot)
        elif family=="anisotropic_scale":
            sy=g.uniform(.55,.85);sx=g.uniform(1.1,1.4)
            params={"scale":[sx,sy],"pivot":pivot};m=around([sx,0,0,sy],pivot)
        elif family=="reflect":
            theta=g.uniform(-math.pi,math.pi)
            params={"axis_angle":theta,"pivot":pivot}
            m=around([math.cos(2*theta),math.sin(2*theta),math.sin(2*theta),-math.cos(2*theta)],pivot)
        elif family=="shear":
            k=g.choice((-1,1))*g.uniform(.12,.45)
            params={"shear_x":k,"pivot":pivot};m=around([1,0,k,1],pivot)
        else:
            first=rotation(angle,pivot)
            second=around([s,0,.15,s],pivot)
            combined=multiply(second,first)
            if family=="compose":
                params={"first":first,"second":second};m=combined
            else:
                params={"matrix":combined};m=inverse(combined)
        dest=[apply(m,p) for p in points]
        require(all(.01<=v<=.99 for p in dest for v in p),"transformed points outside canvas")
        d=det(m)
        require(abs(d)>EPS and close(signed_area(dest),signed_area(points)*d),"area invariant")
        inv=inverse(m)
        require(all(same(apply(inv,q),p) for p,q in zip(points,dest)),"inverse invariant")
        if family in ("translate","rotate","reflect"):
            require(all(close(distance(a,b),distance(x,y)) for a,b,x,y in
                        zip(points,points[1:]+points[:1],dest,dest[1:]+dest[:1])),"rigid length invariant")
        if family=="reflect":
            require(d<0 and all(same(apply(m,q),p) for p,q in zip(points,dest)),"reflection invariant")
        if family=="compose":
            require(all(same(apply(second,apply(first,p)),q) for p,q in zip(points,dest)),"composition order")
        if family=="inverse":
            require(all(same(apply(combined,q),p) for p,q in zip(points,dest)),"inverse operation")
        source={"operation":family,"source":path(points,closed=True),"parameters":params}
        target={"matrix":m,"program":path(dest,closed=True)}
        metrics={"determinant":d,"source_signed_area":signed_area(points),
                 "target_signed_area":signed_area(dest),"orientation_reversed":d<0}
    identity=digest(canonical({"input":source,"target":target}))
    return {"schema":ROW,"sample_id":identity,"input":source,"target":target,
            "measurements":metrics,"provenance":{"source":"original_analytic_formula",
              "seed_group":group,"index":index},**FLAGS}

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
    stage=Path(tempfile.mkdtemp(prefix=".a7-transforms-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate relation or input")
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
            require(row["sample_id"] not in seen,"duplicate relation")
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
        p.exit(2,f"transform corpus rejected: {e}\n")

if __name__=="__main__":
    main()
