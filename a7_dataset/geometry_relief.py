"""Original 2.5D height surfaces and piecewise-linear contour lessons, no raster."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical, digest, require, FLAGS, SPLITS
from . import foundation_geometry as foundation

SCHEMA = "A7_RELIEF_CORPUS_V1"
ROW = "A7_RELIEF_SAMPLE_V1"
REQUEST = "A7_RELIEF_REQUEST_V1"
TARGET = "A7_HEIGHT_SURFACE_V1"
ROCKS = {"boulder":(10,.74,.55), "flat_slab":(8,.93,.35),
         "jagged_rock":(9,.60,1.), "rock_spire":(7,.36,.65)}
TERRAINS = ("hill","ridge","valley","dune","terrace","basin")
FAMILIES = tuple(ROCKS)+TERRAINS
RANGES = {"radius_x":(.20,.29),"radius_y":(.14,.23),"height":(.08,.26),
          "roughness":(.08,.22),"rotation":(-math.pi,math.pi),"phase":(0.,math.tau)}
EPS=1e-10
GRID=7

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid relief request")
    foundation.config({**spec,"schema":foundation.REQUEST})
    return spec

def number(v,lo,hi):
    return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi

def clamp(v):
    return max(0.,min(1.,v))

def position(u,v,z,p):
    x,y=u*p["radius_x"],v*p["radius_y"]
    c,s=math.cos(p["rotation"]),math.sin(p["rotation"])
    return [.5+c*x-s*y,.5+s*x+c*y,z*p["height"]]

def rock(family,p):
    n,inner,detail=ROCKS[family]
    # Two corresponding radial rings. Positive radius, fixed angular order
    # and proportional inner radius ensure non-overlapping XY triangles.
    vertices=[position(0.,0.,1.,p)]
    for scale in (.48,1.):
        for i in range(n):
            t=i*math.tau/n
            wave=math.sin(3*t+p["phase"])
            radius=scale*(1.+detail*p["roughness"]*wave)
            z=clamp(inner+.45*p["roughness"]*math.cos(2*t+p["phase"])) if scale<1 else 0.
            vertices.append(position(radius*math.cos(t),radius*math.sin(t),z,p))
    triangles=[]
    for i in range(n):
        j=(i+1)%n
        a,b=1+i,1+j
        c,d=1+n+i,1+n+j
        triangles.extend(([0,a,b],[a,c,d],[a,d,b]))
    return vertices,triangles,list(range(1+n,1+2*n))

def elevation(family,u,v,p):
    # All fields use original deterministic analytic expressions. The
    # sampled surface is piecewise linear, not the continuous formula.
    if family=="hill":
        base=1.-.5*(u*u+v*v)
    elif family=="ridge":
        base=1.-abs(v)*.82-.12*u*u
    elif family=="valley":
        base=.13+.72*abs(v)+.08*u*u
    elif family=="dune":
        base=.48+.38*math.sin(math.pi*(u+.22*v)+p["phase"])
    elif family=="terrace":
        base=.15+.25*min(3,int((u+1.)*2.))
    elif family=="basin":
        base=.10+.80*min(1.,(u*u+v*v)/1.5)
    else:
        raise ValueError("unknown terrain")
    return clamp(base+.35*p["roughness"]*math.sin(3*u+p["phase"])*math.cos(3*v-p["phase"]))

def terrain(family,p):
    n=GRID
    vertices=[]
    for j in range(n):
        for i in range(n):
            u,v=2*i/(n-1)-1,2*j/(n-1)-1
            vertices.append(position(u,v,elevation(family,u,v,p),p))
    triangles=[]
    for j in range(n-1):
        for i in range(n-1):
            a=j*n+i;b=a+1;c=a+n;d=c+1
            if (i+j)%2:
                triangles.extend(([a,b,c],[b,d,c]))
            else:
                triangles.extend(([a,b,d],[a,d,c]))
    boundary=(list(range(n))+[j*n+n-1 for j in range(1,n)]+
              [(n-1)*n+i for i in range(n-2,-1,-1)]+[j*n for j in range(n-2,0,-1)])
    return vertices,triangles,boundary

def edge_key(a,b):
    return tuple(sorted((a,b)))

def xy_area(vertices,ids):
    return .5*sum(vertices[a][0]*vertices[b][1]-vertices[b][0]*vertices[a][1]
                  for a,b in zip(ids,ids[1:]+ids[:1]))

def path(points,closed=False):
    require(len(points)>=2,"degenerate path")
    cmds=[{"op":"moveTo","args":points[0][:2]}]
    cmds.extend({"op":"lineTo","args":p[:2]} for p in points[1:])
    if closed:
        cmds.append({"op":"closePath","args":[]})
    return {"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down","commands":cmds}

def normal(a,b,c):
    u=[b[i]-a[i] for i in range(3)]
    v=[c[i]-a[i] for i in range(3)]
    cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
    size=math.hypot(*cross)
    require(cross[2]>EPS and size>EPS,"degenerate or reversed face")
    unit=[x/size for x in cross]
    return unit,.5*size,.5*cross[2]

def intersections(vertices,triangles,level):
    # Level-set segments per triangle. Canonical edge orientation gives
    # identical endpoints on shared edges. Coplanar triangles are omitted;
    # an isolated level vertex has no segment. Coincident segments deduped.
    cache={};seen=set();segments=[]
    for face_id,face in enumerate(triangles):
        if all(vertices[i][2]==level for i in face):
            continue
        found={}
        for i,j in zip(face,face[1:]+face[:1]):
            key=edge_key(i,j);a,b=(vertices[k] for k in key)
            for k in key:
                if vertices[k][2]==level:
                    found[("vertex",k)]=vertices[k]
            if (a[2]<level<b[2]) or (b[2]<level<a[2]):
                if key not in cache:
                    t=(level-a[2])/(b[2]-a[2])
                    cache[key]=[a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]),level]
                found[("edge",*key)]=cache[key]
        if len(found)==2:
            keys=tuple(sorted(found))
            if keys in seen:
                continue
            seen.add(keys)
            points=[found[k] for k in keys]
            if math.dist(*points)>EPS:
                segments.append({"face":face_id,"endpoints_xyz":points,
                                 "program":path(points)})
        else:
            require(len(found)<=1,"ambiguous triangle contour")
    return segments

def construct(family,params):
    require(family in FAMILIES and isinstance(params,dict) and set(params)==set(RANGES),
            "invalid relief request")
    require(all(number(params[k],*bounds) for k,bounds in RANGES.items()),"invalid parameter")
    vertices,triangles,boundary=rock(family,params) if family in ROCKS else terrain(family,params)
    require(all(.01<=x<=.99 and .01<=y<=.99 and 0<=z<=params["height"]
                for x,y,z in vertices),"out of bounds")
    faces=[];incidence=Counter()
    for face in triangles:
        require(len(set(face))==3,"degenerate face")
        n,surface,projected=normal(*(vertices[i] for i in face))
        for a,b in zip(face,face[1:]+face[:1]):
            incidence[edge_key(a,b)]+=1
        faces.append({"vertices":face,"normal_xyz":n,"area_xyz":surface,
                      "area_xy":projected,"slope_rad":math.atan2(math.hypot(n[0],n[1]),n[2])})
    border={edge_key(a,b) for a,b in zip(boundary,boundary[1:]+boundary[:1])}
    require(set(k for k,v in incidence.items() if v==1)==border
            and all(v in (1,2) for v in incidence.values()),"invalid edge incidence")
    projected=math.fsum(f["area_xy"] for f in faces)
    require(math.isclose(projected,xy_area(vertices,boundary),rel_tol=1e-9,abs_tol=EPS),
            "projected area mismatch")
    lo,hi=min(v[2] for v in vertices),max(v[2] for v in vertices)
    require(hi-lo>EPS,"flat relief")
    contours=[]
    for fraction in (.25,.5,.75):
        level=lo+fraction*(hi-lo)
        segments=intersections(vertices,triangles,level)
        require(segments,"empty interior level")
        contours.append({"height":level,"segments":segments})
    return {"schema":TARGET,"coordinates":"normalized_x_right_y_down_z_height",
            "vertices_xyz":vertices,"faces":faces,"boundary_indices":boundary,
            "footprint":path([vertices[i] for i in boundary],True),
            "contours":contours,"min_z":lo,"max_z":hi,
            "projected_area":projected,"surface_area":math.fsum(f["area_xyz"] for f in faces),
            "scope":"piecewise_linear_height_surface_no_overhang_or_raster",
            "boundary_mode":"open_patch" if family in TERRAINS else "zero_height_perimeter"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,
            "invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    params={k:g.uniform(*bounds) for k,bounds in RANGES.items()}
    src={"operation":"construct_height_surface","family":family,"parameters":params}
    target=construct(family,params)
    metrics={"vertices":len(target["vertices_xyz"]),"faces":len(target["faces"]),
             "height_range":target["max_z"]-target["min_z"],
             "projected_area":target["projected_area"],"surface_area":target["surface_area"],
             "contour_segments":sum(len(c["segments"]) for c in target["contours"])}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-relief-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate relief or input")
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
            require(row["sample_id"] not in seen,"duplicate relief")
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
        p.exit(2,f"relief corpus rejected: {e}\n")

if __name__=="__main__":
    main()
