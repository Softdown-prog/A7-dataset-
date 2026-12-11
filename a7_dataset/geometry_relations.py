"""Original exact-grid region algebra and elementary intersection lessons."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from fractions import Fraction
from .foundation_geometry import canonical,digest,require,FLAGS,SPLITS

SCHEMA="A7_RELATION_CORPUS_V1"
ROW="A7_RELATION_SAMPLE_V1"
REQUEST="A7_RELATION_REQUEST_V1"
FAMILIES=("segment_cross","segment_parallel","segment_overlap",
          "circle_cross","circle_tangent","circle_disjoint",
          "union","intersection","difference","xor")
GRID=1000
BOOL=FAMILIES[6:]
EPS=1e-9

def config(spec):
    require(isinstance(spec,dict) and set(spec)=={"schema","train_seeds","validation_seeds","per_family_per_seed"}
            and spec["schema"]==REQUEST,"invalid relation request")
    for k in ("train_seeds","validation_seeds"):
        s=spec[k]
        require(isinstance(s,list) and s and all(type(x) is int for x in s)
                and len(s)==len(set(s)),"invalid seed groups")
    require(not set(spec["train_seeds"])&set(spec["validation_seeds"]),"seed overlap")
    require(type(spec["per_family_per_seed"]) is int and spec["per_family_per_seed"]>0,"invalid count")
    return spec

def sub(a,b):
    return [a[0]-b[0],a[1]-b[1]]

def add(a,b,k=1):
    return [a[0]+k*b[0],a[1]+k*b[1]]

def cross(a,b):
    return a[0]*b[1]-a[1]*b[0]

def dot(a,b):
    return a[0]*b[0]+a[1]*b[1]

def fraction_point(a):
    return [[Fraction(x).numerator,Fraction(x).denominator] for x in a]

def segment_relation(a,b):
    """Closed segments with nonzero length. Rational intersection, no epsilon."""
    p,q=a[0],b[0];u=sub(a[1],p);v=sub(b[1],q)
    require(dot(u,u)>0 and dot(v,v)>0,"zero length")
    w=sub(q,p);d=cross(u,v)
    if d:
        t=Fraction(cross(w,v),d);s=Fraction(cross(w,u),d)
        if 0<=t<=1 and 0<=s<=1:
            x=add(p,u,t)
            return {"kind":"point","points_rational":[fraction_point(x)],
                    "parameter_a":[t.numerator,t.denominator],
                    "parameter_b":[s.numerator,s.denominator]}
        return {"kind":"none","points_rational":[]}
    if cross(w,u):
        return {"kind":"parallel_disjoint","points_rational":[]}
    t0=Fraction(dot(w,u),dot(u,u))
    t1=Fraction(dot(sub(b[1],p),u),dot(u,u))
    lo=max(Fraction(0),min(t0,t1));hi=min(Fraction(1),max(t0,t1))
    if lo>hi:
        return {"kind":"collinear_disjoint","points_rational":[]}
    if lo==hi:
        return {"kind":"point","points_rational":[fraction_point(add(p,u,lo))]}
    return {"kind":"overlap","points_rational":[fraction_point(add(p,u,lo)),
                                                  fraction_point(add(p,u,hi))]}

def circle_relation(a,b):
    """Circle boundary relations. Classification uses integer squared distances."""
    p,r=a["center"],a["radius"];q,s=b["center"],b["radius"]
    require(r>0 and s>0,"invalid circle")
    v=sub(q,p);d2=dot(v,v)
    if not d2:
        return {"kind":"coincident" if r==s else "contained","points_grid":[]}
    if d2>(r+s)**2:
        return {"kind":"disjoint","points_grid":[]}
    if d2<(r-s)**2:
        return {"kind":"contained","points_grid":[]}
    t=Fraction(r*r-s*s+d2,2*d2)
    mid=add(p,v,t)
    if d2 in ((r+s)**2,(r-s)**2):
        return {"kind":"tangent","points_grid":[[float(x) for x in mid]]}
    h2=Fraction(r*r)-t*t*d2
    require(h2>0,"invalid circle intersection")
    k=math.sqrt(float(h2/d2))
    n=[-v[1],v[0]]
    return {"kind":"cross","points_grid":[add(mid,n,-k),add(mid,n,k)]}

def rect_area(r):
    x,y,X,Y=r
    require(x<X and y<Y,"degenerate rectangle")
    return (X-x)*(Y-y)

def contains(r,x,y):
    return r[0]<=x<r[2] and r[1]<=y<r[3]

def membership(op,a,b):
    if op=="union":return a or b
    if op=="intersection":return a and b
    if op=="difference":return a and not b
    if op=="xor":return a!=b
    raise ValueError("unknown region operation")

def region(op,a,b):
    """Exact non-overlapping rectangular partition, not a traced outer contour."""
    rect_area(a);rect_area(b)
    xs=sorted(set((a[0],a[2],b[0],b[2])))
    ys=sorted(set((a[1],a[3],b[1],b[3])))
    cells=[]
    for x,X in zip(xs,xs[1:]):
        for y,Y in zip(ys,ys[1:]):
            mx,my=Fraction(x+X,2),Fraction(y+Y,2)
            if membership(op,contains(a,mx,my),contains(b,mx,my)):
                cells.append([x,y,X,Y])
    return cells

def overlap_area(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))

def program(cells):
    return {"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
            "commands":[{"op":"rect","args":[x/GRID,y/GRID,(X-x)/GRID,(Y-y)/GRID]}
                        for x,y,X,Y in cells]}

def rect_pair(g,index):
    # Five distinct topologies, balanced by index in the registered batch.
    scenario=("partial","contained","disjoint","edge_touch","identical")[index%5]
    x,y=g.randint(120,220),g.randint(120,220)
    w,h=g.randint(190,260),g.randint(190,260)
    a=[x,y,x+w,y+h]
    if scenario=="partial":
        dx,dy=g.randint(35,w-35),g.randint(35,h-35)
        b=[x+dx,y+dy,x+w+g.randint(30,150),y+h+g.randint(30,150)]
    elif scenario=="contained":
        b=[x+g.randint(10,50),y+g.randint(10,50),x+w-g.randint(10,50),y+h-g.randint(10,50)]
    elif scenario=="disjoint":
        X=x+w+g.randint(20,90)
        b=[X,y+20,X+g.randint(80,150),y+h-20]
    elif scenario=="edge_touch":
        X=x+w
        b=[X,y+20,X+g.randint(80,150),y+h-20]
    else:
        b=a.copy()
    if g.choice((False,True)):
        a,b=b,a
    return a,b,scenario

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    if family in BOOL:
        a,b,scenario=rect_pair(g,index)
        cells=region(family,a,b)
        aa,bb,i=rect_area(a),rect_area(b),overlap_area(a,b)
        expected={"union":aa+bb-i,"intersection":i,"difference":aa-i,"xor":aa+bb-2*i}[family]
        require(sum(map(rect_area,cells))==expected,"area identity")
        require(all(overlap_area(c,d)==0 for j,c in enumerate(cells) for d in cells[j+1:]),"overlapping cells")
        for c in cells:
            require(all(0<=v<=GRID for v in c),"outside canvas")
        src={"operation":family,"a_rect_grid":a,"b_rect_grid":b,"grid":GRID}
        target={"cells_grid":cells,"program":program(cells),"fill_rule":"nonzero",
                "representation":"nonoverlapping_rectangular_partition"}
        metrics={"area_grid_squared":expected,"scenario":scenario,"operand_overlap_grid_squared":i}
    elif family.startswith("segment"):
        p=[g.randint(420,580),g.randint(420,580)]
        u=[g.randint(50,90),g.randint(20,55)*g.choice((-1,1))]
        v=[-u[1],u[0]]
        a=[add(p,u,-2),add(p,u,2)]
        if family=="segment_cross":
            b=[add(p,v,-2),add(p,v,2)]
            expected="point"
        elif family=="segment_parallel":
            q=add(p,v,1)
            b=[add(q,u,-2),add(q,u,2)]
            expected="parallel_disjoint"
        else:
            b=[add(p,u,-1),add(p,u,3)]
            expected="overlap"
        if g.choice((False,True)):
            a.reverse()
        if g.choice((False,True)):
            b.reverse()
        target=segment_relation(a,b)
        require(target["kind"]==expected,"segment classification")
        for point in target["points_rational"]:
            x=[Fraction(*v) for v in point]
            for seg in (a,b):
                direction=sub(seg[1],seg[0]);w=sub(x,seg[0])
                require(cross(w,direction)==0 and 0<=dot(w,direction)<=dot(direction,direction),
                        "intersection not on segment")
        src={"operation":"segment_relation","a_segment_grid":a,"b_segment_grid":b,"grid":GRID}
        metrics={"scenario":family,"intersection_count":len(target["points_rational"])}
    else:
        p=[g.randint(280,430),g.randint(350,500)]
        # Pythagorean directions permit exact integer tangency classification.
        vx,vy,L=g.choice(((1,0,1),(0,1,1),(3,4,5),(4,-3,5),(3,-4,5)))
        r,s=g.randint(70,105),g.randint(70,105)
        r-=r%L;s-=s%L
        if family=="circle_cross":
            d=((r+s)//2)//L*L
            expected="cross"
        elif family=="circle_tangent":
            d=r+s;expected="tangent"
        else:
            d=r+s+L*g.randint(3,10);expected="disjoint"
        q=add(p,[vx,vy],d//L)
        a={"center":p,"radius":r};b={"center":q,"radius":s}
        if g.choice((False,True)):
            a,b=b,a
        target=circle_relation(a,b)
        require(target["kind"]==expected,"circle classification")
        for x in target["points_grid"]:
            for circle in (a,b):
                w=sub(x,circle["center"])
                require(math.isclose(dot(w,w),circle["radius"]**2,rel_tol=EPS,abs_tol=EPS),
                        "intersection not on circle")
        for circle in (a,b):
            require(all(circle["radius"]<=v<=GRID-circle["radius"] for v in circle["center"]),
                    "circle outside canvas")
        src={"operation":"circle_boundary_relation","a_circle_grid":a,"b_circle_grid":b,"grid":GRID}
        metrics={"scenario":family,"intersection_count":len(target["points_grid"])}
    identity=digest(canonical({"input":src,"target":target}))
    return {"schema":ROW,"sample_id":identity,"input":src,"target":target,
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-relations-",dir=output.parent))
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
        p.exit(2,f"relation corpus rejected: {e}\n")

if __name__=="__main__":
    main()
