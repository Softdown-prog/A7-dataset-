"""Original convex volume and orthographic projection lessons, without rasterization."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical,digest,require,FLAGS,SPLITS

SCHEMA="A7_VOLUME_CORPUS_V1"
ROW="A7_VOLUME_SAMPLE_V1"
REQUEST="A7_VOLUME_REQUEST_V1"
FAMILIES=("box","triangular_prism","hexagonal_prism","roof_wedge","pyramid",
          "frustum","cylinder_polygonal","cone_polygonal","octahedron","ellipsoid_polygonal")
EPS=1e-9

def config(spec):
    require(isinstance(spec,dict) and set(spec)=={"schema","train_seeds","validation_seeds","per_family_per_seed"}
            and spec["schema"]==REQUEST,"invalid volume request")
    for k in ("train_seeds","validation_seeds"):
        v=spec[k]
        require(isinstance(v,list) and v and all(type(s) is int for s in v)
                and len(set(v))==len(v),"invalid seed groups")
    require(not set(spec["train_seeds"])&set(spec["validation_seeds"]),"seed overlap")
    require(type(spec["per_family_per_seed"]) is int and spec["per_family_per_seed"]>0,"invalid count")
    return spec

def sub(a,b):
    return [x-y for x,y in zip(a,b)]

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))

def cross(a,b):
    return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]

def norm(a):
    return math.sqrt(dot(a,a))

def centroid(vertices):
    return [sum(p[i] for p in vertices)/len(vertices) for i in range(3)]

def ring(n,rx,ry,z,phase=0):
    return [[rx*math.cos(phase+i*math.tau/n),ry*math.sin(phase+i*math.tau/n),z]
            for i in range(n)]

def connect_rings(faces,start,n):
    for i in range(n):
        j=(i+1)%n
        faces.append([start+i,start+j,start+n+j,start+n+i])

def prism(base,height,scale=1):
    n=len(base)
    vertices=[[x,y,-height/2] for x,y in base]+[[x*scale,y*scale,height/2] for x,y in base]
    faces=[list(range(n)),list(range(n,2*n))]
    connect_rings(faces,0,n)
    return vertices,faces

def pointed(base,height):
    n=len(base)
    vertices=[[x,y,-height/2] for x,y in base]+[[0,0,height/2]]
    return vertices,[list(range(n))]+[[i,(i+1)%n,n] for i in range(n)]

def signed_area(poly):
    return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1]))/2

def hull(points):
    pts=sorted(set(tuple(p) for p in points))
    def turn(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def half(seq):
        out=[]
        for p in seq:
            while len(out)>1 and turn(out[-2],out[-1],p)<=EPS:
                out.pop()
            out.append(p)
        return out
    return half(pts)[:-1]+half(reversed(pts))[:-1]

def mesh(family,dimensions):
    require(family in FAMILIES,"unknown solid")
    w,d,h=dimensions["width"],dimensions["depth"],dimensions["height"]
    require(all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in (w,d,h)),
            "invalid dimensions")
    rx,ry=w/2,d/2
    rectangle=[[-rx,-ry],[rx,-ry],[rx,ry],[-rx,ry]]
    expected=None
    if family=="roof_wedge":
        # triangular x/z profile extruded along y; flat floor and ridge.
        base=[[-rx,-h/2],[rx,-h/2],[0,h/2]]
        v,f=prism(base,d)
        vertices=[[x,z,y] for x,y,z in v];faces=f
        expected=w*d*h/2
    elif family=="octahedron":
        vertices=ring(4,rx,ry,0)+[[0,0,h/2],[0,0,-h/2]]
        faces=[[i,(i+1)%4,j] for j in (4,5) for i in range(4)]
        expected=w*d*h/6
    elif family=="ellipsoid_polygonal":
        n,levels=16,8
        vertices=[];faces=[]
        for j in range(1,levels):
            a=-math.pi/2+j*math.pi/levels
            vertices+=ring(n,rx*math.cos(a),ry*math.cos(a),h/2*math.sin(a))
        for j in range(levels-2):
            connect_rings(faces,j*n,n)
        bottom=len(vertices);top=bottom+1
        vertices += [[0,0,-h/2],[0,0,h/2]]
        faces += [[bottom,i,(i+1)%n] for i in range(n)]
        start=(levels-2)*n
        faces += [[top,start+i,start+(i+1)%n] for i in range(n)]
    else:
        n={"triangular_prism":3,"hexagonal_prism":6,
           "cylinder_polygonal":24,"cone_polygonal":24}.get(family)
        base=[p[:2] for p in ring(n,rx,ry,0)] if n else rectangle
        area=abs(signed_area(base))
        if family in ("pyramid","cone_polygonal"):
            vertices,faces=pointed(base,h);expected=area*h/3
        else:
            k=dimensions["top_scale"] if family=="frustum" else 1.
            require(0<k<=1,"invalid top scale")
            vertices,faces=prism(base,h,k)
            expected=area*h*(1+k+k*k)/3
    return vertices,faces,expected

def face_vector(vertices,face):
    p=vertices[face[0]]
    result=[0.,0.,0.]
    for i in range(1,len(face)-1):
        a=cross(sub(vertices[face[i]],p),sub(vertices[face[i+1]],p))
        result=[x+y for x,y in zip(result,a)]
    return result

def orient_and_check(vertices,faces):
    center=centroid(vertices);edges=Counter();oriented=[];normals=[];areas=[];volume=0.
    for face in faces:
        require(len(set(face))==len(face) and len(face)>=3,"degenerate face")
        a=face_vector(vertices,face)
        length=norm(a);require(length>EPS,"zero face area")
        if dot(a,sub(vertices[face[0]],center))<0:
            face=list(reversed(face));a=[-x for x in a]
        normal=[x/length for x in a]
        p=vertices[face[0]]
        require(all(abs(dot(normal,sub(vertices[i],p)))<EPS for i in face),"nonplanar face")
        require(all(dot(normal,sub(q,p))<=EPS for q in vertices),"nonconvex solid")
        for i,j in zip(face,face[1:]+face[:1]):
            edges[i,j]+=1
        for i in range(1,len(face)-1):
            volume+=dot(p,cross(vertices[face[i]],vertices[face[i+1]]))/6
        oriented.append(face);normals.append(normal);areas.append(length/2)
    require(all(n==1 and edges[j,i]==1 for (i,j),n in edges.items()),"open or nonmanifold mesh")
    require(len(vertices)-len(edges)//2+len(faces)==2 and volume>EPS,"invalid closed volume")
    return oriented,normals,areas,volume

def project(vertices,faces,normals,areas,camera):
    yaw,elev,scale=camera["yaw"],camera["elevation"],camera["scale"]
    sy,cy=math.sin(yaw),math.cos(yaw);se,ce=math.sin(elev),math.cos(elev)
    right=[cy,-sy,0.]
    down=[sy*se,cy*se,-ce]
    toward=[sy*ce,cy*ce,se]
    require(all(abs(dot(a,b))<EPS for a,b in ((right,down),(right,toward),(down,toward))),"camera not orthogonal")
    projected=[[.5+scale*dot(p,right),.5+scale*dot(p,down)] for p in vertices]
    depth=[dot(p,toward) for p in vertices]
    require(all(.01<=v<=.99 for p in projected for v in p),"clipped projection")
    visible=[];area_sum=0.
    for i,(face,normal,area) in enumerate(zip(faces,normals,areas)):
        facing=dot(normal,toward)
        if facing<=EPS:
            continue
        poly=[projected[j] for j in face]
        a=abs(signed_area(poly))
        require(math.isclose(a,area*facing*scale*scale,abs_tol=EPS),"projected face area mismatch")
        area_sum+=a
        commands=[{"op":"moveTo","args":poly[0]}]+[{"op":"lineTo","args":p} for p in poly[1:]]+[{"op":"closePath","args":[]}]
        visible.append({"face_id":i,"vertex_ids":face,"normal_xyz":normal,
                        "vertex_depth":[depth[j] for j in face],
                        "program":{"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
                                   "commands":commands}})
    outline=hull(projected);outline_area=abs(signed_area(outline))
    require(visible and math.isclose(area_sum,outline_area,abs_tol=1e-8),
            "visible faces do not cover convex silhouette")
    return {"projected_xy":projected,"depth":depth,"visible_faces":visible,
            "silhouette_xy":outline},outline_area

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    dims={"width":g.uniform(.22,.48),"depth":g.uniform(.20,.46),"height":g.uniform(.23,.50)}
    if family=="frustum":
        dims["top_scale"]=g.uniform(.35,.75)
    camera={"yaw":g.uniform(-math.pi,math.pi),"elevation":g.uniform(.22,.95),"scale":g.uniform(.8,1.1)}
    vertices,faces,expected=mesh(family,dims)
    faces,normals,areas,volume=orient_and_check(vertices,faces)
    if expected is not None:
        require(math.isclose(volume,expected,rel_tol=EPS,abs_tol=EPS),"analytic volume mismatch")
    if family=="ellipsoid_polygonal":
        continuous=math.pi*dims["width"]*dims["depth"]*dims["height"]/6
        require(.8*continuous<volume<continuous,"ellipsoid approximation outside expected range")
    view,outline_area=project(vertices,faces,normals,areas,camera)
    src={"operation":"construct_and_project","family":family,"dimensions":dims,"camera":camera}
    target={"schema":"A7_CONVEX_SOLID_PROJECTION_V1","vertices_xyz":vertices,"faces":faces,
            "face_normals_xyz":normals,**view}
    metrics={"mesh_volume":volume,"surface_area":sum(areas),"silhouette_area":outline_area,
             "visible_face_count":len(view["visible_faces"]),"vertex_count":len(vertices)}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-volume-",dir=output.parent))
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
        p.exit(2,f"volume corpus rejected: {e}\n")

if __name__=="__main__":
    main()
