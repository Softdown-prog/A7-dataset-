"""Exact rational contacts of shared-affine-x quadratic/cubic Bezier graphs."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical, digest, require, FLAGS, SPLITS
from . import foundation_geometry as foundation

SCHEMA="A7_BEZIER_CONTACT_CORPUS_V1"
ROW="A7_BEZIER_CONTACT_SAMPLE_V1"
REQUEST="A7_BEZIER_CONTACT_REQUEST_V1"
TARGET="A7_BEZIER_GRAPH_CONTACT_V1"
GRID=1000000
DEN=16
FAMILIES=("quadratic_cross","quadratic_two_crossings","quadratic_tangent",
          "quadratic_disjoint","quadratic_endpoint","cubic_three_crossings",
          "cubic_tangent_cross","cubic_stationary_cross","cubic_disjoint","cubic_coincident")

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid contact request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def trim(poly):
    p=[Fraction(v) for v in poly]
    while p and not p[-1]:
        p.pop()
    return p

def mul(a,b):
    out=[Fraction(0)]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):
            out[i+j]+=x*y
    return trim(out)

def value(p,t):
    result=Fraction(0)
    for c in reversed(p):
        result=result*t+c
    return result

def derivative(p):
    return trim([i*p[i] for i in range(1,len(p))])

def divide(a,b):
    a,b=trim(a),trim(b)
    require(bool(b),"zero divisor")
    q=[Fraction(0)]*max(0,len(a)-len(b)+1)
    while a and len(a)>=len(b):
        k=len(a)-len(b);c=a[-1]/b[-1];q[k]=c
        for j,v in enumerate(b):
            a[j+k]-=c*v
        a=trim(a)
    return trim(q),a

def variations(seq,t):
    signs=[(x>0)-(x<0) for p in seq if (x:=value(p,t))]
    return sum(a!=b for a,b in zip(signs,signs[1:]))

def interior_root_count(p):
    """Sturm count for nonzero rational polynomial with non-root endpoints."""
    p=trim(p)
    require(bool(p) and value(p,Fraction(0)) and value(p,Fraction(1)),
            "residual endpoint root")
    if len(p)==1:
        return 0
    seq=[p,derivative(p)]
    while seq[-1]:
        _,rem=divide(seq[-2],seq[-1])
        if not rem:
            break
        seq.append([-v for v in rem])
    return variations(seq,Fraction(0))-variations(seq,Fraction(1))

def bernstein_to_power(values):
    n=len(values)-1
    out=[Fraction(0)]*(n+1)
    for i,b in enumerate(values):
        for j in range(n-i+1):
            out[i+j]+=b*math.comb(n,i)*math.comb(n-i,j)*(-1)**j
    return trim(out)

def power_to_bernstein(poly,n):
    require(len(poly)<=n+1,"degree exceeds curve")
    return [sum((Fraction(poly[k])*math.comb(i,k)/math.comb(n,k)
                 for k in range(min(i+1,len(poly)))),Fraction(0))
            for i in range(n+1)]

def rational(x):
    x=Fraction(x)
    return [x.numerator,x.denominator]

def evaluate(points,t):
    n=len(points)-1
    return [sum((Fraction(p[j])*math.comb(n,i)*t**i*(1-t)**(n-i)
                 for i,p in enumerate(points)),Fraction(0)) for j in (0,1)]

def program(points):
    op="quadraticCurveTo" if len(points)==3 else "bezierCurveTo"
    return {"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
            "commands":[{"op":"moveTo","args":[v/GRID for v in points[0]]},
                        {"op":op,"args":[v/GRID for p in points[1:] for v in p]}]}

def construct(a,b):
    """Same degree and strictly increasing affine x; roots on t=k/16.

    Exact factor division gives multiplicity; Sturm rejects unrepresented
    interior roots. Coincidence is a full interval, not a finite point list.
    """
    require(isinstance(a,list) and isinstance(b,list) and len(a)==len(b) and len(a) in (3,4),
            "unsupported curve degree")
    for curve in (a,b):
        require(all(isinstance(p,list) and len(p)==2 and
                    all(type(v) is int and 0<=v<=GRID for v in p) for p in curve),
                "invalid control point")
    n=len(a)-1
    step=a[1][0]-a[0][0]
    require(step>0 and all(p[0]==q[0]==a[0][0]+i*step for i,(p,q) in enumerate(zip(a,b))),
            "shared increasing affine x required")
    poly=bernstein_to_power([p[1]-q[1] for p,q in zip(a,b)])
    result={"schema":TARGET,"grid":GRID,"parameter_denominator":DEN,
            "degree":n,"a_program":program(a),"b_program":program(b),
            "scope":"shared_affine_x_exact_rational_contacts_only"}
    if not poly:
        return {**result,"relation":"coincident","contacts":[],
                "coincident_parameter_interval":[[0,1],[1,1]]}
    residual=poly[:];contacts=[]
    for k in range(DEN+1):
        t=Fraction(k,DEN);m=0
        while len(residual)>1 and value(residual,t)==0:
            residual,rem=divide(residual,[-t,Fraction(1)])
            require(not rem,"exact root factor failure")
            m+=1
        if m:
            point=evaluate(a,t)
            require(point==evaluate(b,t),"contact evaluation mismatch")
            kind="endpoint" if k in (0,DEN) else "crossing" if m%2 else "tangent"
            contacts.append({"t":rational(t),"u":rational(t),"multiplicity":m,
                             "kind":kind,"point_grid_rational":[rational(v) for v in point],
                             "stationary_crossing":kind=="crossing" and m>1})
    require(interior_root_count(residual)==0,"intersection outside supported rational lattice")
    return {**result,"relation":"finite" if contacts else "disjoint","contacts":contacts,
            "coincident_parameter_interval":None}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    n=2 if family.startswith("quadratic") else 3
    k,l,m=sorted(g.sample(range(2,15),3))
    factors=[];expected=[];poly=[Fraction(1)]
    if family=="quadratic_cross":
        factors=[k];expected=[(k,1)]
    elif family=="quadratic_two_crossings":
        factors=[k,m];expected=[(k,1),(m,1)]
    elif family=="quadratic_tangent":
        factors=[l,l];expected=[(l,2)]
    elif family=="quadratic_endpoint":
        k=g.choice((0,DEN));factors=[k];expected=[(k,1)]
    elif family=="cubic_three_crossings":
        factors=[k,l,m];expected=[(k,1),(l,1),(m,1)]
    elif family=="cubic_tangent_cross":
        factors=[k,k,m];expected=[(k,2),(m,1)]
    elif family=="cubic_stationary_cross":
        factors=[l,l,l];expected=[(l,3)]
    elif family.endswith("disjoint"):
        poly=mul([-l,DEN],[-l,DEN]);poly[0]+=g.randint(2,9)
        if n==3:
            poly=mul(poly,[1,DEN])
    else:
        poly=[]
    for root in factors:
        poly=mul(poly,[-root,DEN])
    # A multiple of six clears all Bernstein denominators for n<=3.
    amplitude=6*g.randint(2,8)*g.choice((-1,1))
    delta=power_to_bernstein([p*amplitude for p in poly],n)
    require(all(d.denominator==1 for d in delta),"noninteger control delta")
    x0=g.randint(120000,220000);step=g.randint(60000,120000)
    a=[[x0+i*step,g.randint(400000,600000)] for i in range(n+1)]
    b=[[p[0],p[1]-int(d)] for p,d in zip(a,delta)]
    src={"operation":"bezier_graph_contacts","grid":GRID,"a_control_grid":a,"b_control_grid":b}
    target=construct(a,b)
    actual=[(Fraction(*c["t"])*DEN,c["multiplicity"]) for c in target["contacts"]]
    require(actual==expected and (target["relation"]=="coincident")==(family=="cubic_coincident"),
            "analytic fixture mismatch")
    metrics={"family":family,"degree":n,"contact_count":len(actual),
             "crossings":sum(c["kind"]=="crossing" for c in target["contacts"]),
             "tangencies":sum(c["kind"]=="tangent" for c in target["contacts"])}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-bezier-contact-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate bezier-contact or input")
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
            require(row["sample_id"] not in seen,"duplicate bezier-contact")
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
        p.exit(2,f"bezier-contact corpus rejected: {e}\n")

if __name__=="__main__":
    main()
