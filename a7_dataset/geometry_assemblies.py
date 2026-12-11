"""Original semantic assemblies of convex extruded parts, no raster rendering."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical,digest,require,FLAGS,SPLITS
from .geometry_volume import prism,orient_and_check,project,signed_area

SCHEMA="A7_ASSEMBLY_CORPUS_V1"
ROW="A7_ASSEMBLY_SAMPLE_V1"
REQUEST="A7_ASSEMBLY_REQUEST_V1"
TARGET="A7_SEMANTIC_ASSEMBLY_V1"
EPS=1e-9

def rect(x,y,X,Y):
    return [(x,y),(X,y),(X,Y),(x,Y)]

def part(id,parent,outline,anchor=None,detail=False):
    return (id,parent,outline,anchor,detail)

# Front-elevation authoring coordinates, 0..100; all polygons convex.
# A child anchor belongs to both parent and child. Decorative leaf parts
# may scale around their anchors independently of the structural parts.
LAYOUTS={
"sword":(
    part("grip",None,rect(44,65,56,88)),
    part("guard","grip",rect(30,60,70,67),(50,65)),
    part("blade","guard",[(50,5),(61,22),(57,60),(43,60),(39,22)],(50,60)),
    part("pommel","grip",[(50,83),(59,89),(50,96),(41,89)],(50,88),True),
    part("ridge","blade",[(50,16),(53,36),(50,55),(47,36)],(50,36),True),
),
"shield":(
    part("body",None,[(15,15),(85,15),(85,56),(50,94),(15,56)]),
    part("boss","body",[(50,32),(65,47),(50,62),(35,47)],(50,47),True),
    part("top_band","body",rect(25,20,75,27),(50,23),True),
    part("stud_left","body",[(25,37),(29,41),(25,45),(21,41)],(25,41),True),
    part("stud_right","body",[(75,37),(79,41),(75,45),(71,41)],(75,41),True),
),
"staff":(
    part("shaft",None,rect(46,23,54,94)),
    part("gem","shaft",[(50,4),(65,18),(50,32),(35,18)],(50,26)),
    part("lower_cap","shaft",rect(43,86,57,94),(50,90),True),
    part("collar","shaft",rect(40,30,60,38),(50,34),True),
),
"helmet":(
    part("shell",None,[(18,72),(18,36),(32,15),(68,15),(82,36),(82,72)]),
    part("visor","shell",rect(24,47,76,62),(50,54)),
    part("nose_guard","visor",rect(46,50,54,76),(50,55),True),
    part("crest","shell",[(44,15),(44,8),(56,8),(56,15)],(50,15)),
    part("rim","shell",rect(18,67,82,74),(50,70),True),
),
"house":(
    part("walls",None,rect(15,40,85,92)),
    part("roof","walls",[(5,40),(50,8),(95,40)],(50,40)),
    part("chimney","roof",rect(63,15,72,32),(67,25)),
    part("door","walls",rect(43,62,57,92),(50,76),True),
    part("window_left","walls",rect(22,50,37,65),(29,57),True),
    part("window_right","walls",rect(63,50,78,65),(70,57),True),
),
"arch":(
    part("pillar_left",None,rect(10,40,28,90)),
    part("spring_left","pillar_left",[(10,40),(28,40),(44,24),(35,8)],(19,40)),
    part("keystone","spring_left",[(35,8),(65,8),(56,24),(44,24)],(39.5,16)),
    part("spring_right","keystone",[(65,8),(56,24),(72,40),(90,40)],(60.5,16)),
    part("pillar_right","spring_right",rect(72,40,90,90),(81,40)),
),
"tower":(
    part("shaft",None,rect(25,28,75,95)),
    part("parapet","shaft",rect(18,18,82,33),(50,30)),
    part("merlon_left","parapet",rect(20,8,34,18),(27,18)),
    part("merlon_mid","parapet",rect(43,8,57,18),(50,18)),
    part("merlon_right","parapet",rect(66,8,80,18),(73,18)),
    part("door","shaft",rect(43,72,57,95),(50,83),True),
    part("window","shaft",rect(45,43,55,58),(50,50),True),
),
"bridge":(
    part("deck",None,rect(8,40,92,53)),
    part("pier_left","deck",rect(18,53,30,90),(24,53)),
    part("pier_right","deck",rect(70,53,82,90),(76,53)),
    part("post_left","deck",rect(18,26,24,40),(21,40)),
    part("post_right","deck",rect(76,26,82,40),(79,40)),
    part("rail","post_left",rect(8,20,92,26),(21,26)),
),
"chest":(
    part("body",None,rect(15,40,85,85)),
    part("lid","body",[(15,40),(25,22),(75,22),(85,40)],(50,40)),
    part("strap_left","body",rect(25,40,32,85),(28,62),True),
    part("strap_right","body",rect(68,40,75,85),(72,62),True),
    part("latch","body",rect(43,36,57,51),(50,45),True),
),
"lantern":(
    part("frame",None,rect(27,30,73,78)),
    part("cap","frame",[(22,30),(35,17),(65,17),(78,30)],(50,30)),
    part("foot","frame",rect(22,78,78,86),(50,78)),
    part("handle","cap",rect(45,8,55,17),(50,17)),
    part("window","frame",rect(34,37,66,71),(50,54),True),
    part("mullion","frame",rect(47,37,53,71),(50,54),True),
),
}
FAMILIES=tuple(LAYOUTS)

def config(spec):
    require(isinstance(spec,dict) and set(spec)=={"schema","train_seeds","validation_seeds","per_family_per_seed"}
            and spec["schema"]==REQUEST,"invalid assembly request")
    for k in ("train_seeds","validation_seeds"):
        v=spec[k]
        require(isinstance(v,list) and v and all(type(s) is int for s in v)
                and len(set(v))==len(v),"invalid seed groups")
    require(not set(spec["train_seeds"])&set(spec["validation_seeds"]),"seed overlap")
    require(type(spec["per_family_per_seed"]) is int and spec["per_family_per_seed"]>0,"invalid count")
    return spec


def contains(poly,p):
    turns=[(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
           for a,b in zip(poly,poly[1:]+poly[:1])]
    return min(turns)>=-EPS or max(turns)<=EPS

def convex(poly):
    require(len(poly)>=3 and len({tuple(p) for p in poly})==len(poly),"degenerate polygon")
    for a,b in zip(poly,poly[1:]+poly[:1]):
        require(math.dist(a,b)>EPS,"zero edge")
        require(all(contains(poly,p) for p in (a,b)),"invalid convex boundary")
    turns=[(b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0])
           for a,b,c in zip(poly,poly[1:]+poly[:1],poly[2:]+poly[:2])]
    require(min(turns)>EPS or max(turns)<-EPS,"non-strictly convex part")
    return abs(signed_area(poly))

def program(poly):
    return {"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
            "commands":[{"op":"moveTo","args":poly[0]}]+
            [{"op":"lineTo","args":p} for p in poly[1:]]+[{"op":"closePath","args":[]}]}

def construct(family,dimensions,camera,detail_scale):
    require(family in LAYOUTS,"unknown assembly")
    w,h,d=dimensions["width"],dimensions["height"],dimensions["depth"]
    require(all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in (w,h,d)),
            "invalid dimensions")
    require(type(detail_scale) in (int,float) and .8<=detail_scale<=1.,"invalid detail scale")
    def transform(p):
        return [.5+(p[0]/100-.5)*w,.5+(p[1]/100-.5)*h]
    parts=[];by_id={};joints=[];total_volume=0.
    for role,parent,raw,anchor,detail in LAYOUTS[family]:
        require(role not in by_id and ((parent is None)==(not parts)),"invalid hierarchy")
        if detail:
            raw=[(anchor[0]+(x-anchor[0])*detail_scale,
                  anchor[1]+(y-anchor[1])*detail_scale) for x,y in raw]
        poly=[transform(p) for p in raw]
        a=convex(poly)
        require(all(.01<=v<=.99 for p in poly for v in p),"clipped front outline")
        thickness=d*(.45 if detail else 1.)
        # Extrude each planar front outline into a closed independent solid.
        # All solids include y=0; anchor contacts therefore exist in XYZ,
        # including shared edges and overlaps. This is not CSG union.
        v,f=prism([[p[0]-.5,.5-p[1]] for p in poly],thickness)
        xyz=[[x,z,y] for x,y,z in v]
        faces,normals,areas,vol=orient_and_check(xyz,f)
        require(math.isclose(vol,a*thickness,rel_tol=1e-8,abs_tol=EPS),"extruded volume mismatch")
        view,_=project(xyz,faces,normals,areas,camera)
        record={"id":role,"parent":parent,"layer":len(parts),"front_outline_xy":poly,
                "front_program":program(poly),"thickness":thickness,"vertices_xyz":xyz,
                "faces":faces,"face_normals_xyz":normals,"projection":view}
        if parent is not None:
            require(parent in by_id and anchor is not None,"missing parent")
            p=transform(anchor)
            require(contains(poly,p) and contains(by_id[parent]["front_outline_xy"],p),
                    "anchor outside one of the connected parts")
            joints.append({"parent":parent,"child":role,"anchor_xy":p,
                           "anchor_xyz":[p[0]-.5,0,.5-p[1]]})
        by_id[role]=record;parts.append(record);total_volume+=vol
    # Explicit architectural free-space probes; only applied to relevant
    # families. These certify specified points, not the entire void topology.
    probes={"arch":[(40,55),(50,35),(60,75)],"bridge":[(50,65),(50,82)]}.get(family,[])
    openings=[transform(p) for p in probes]
    require(all(not contains(p["front_outline_xy"],q) for q in openings for p in parts),
            "required opening obstructed")
    require(len(joints)==len(parts)-1,"disconnected assembly")
    return {"schema":TARGET,"parts":parts,"contacts":joints,
            "opening_probes_xy":openings,"projection_scope":"per_part_no_global_occlusion",
            "front_layer_order":[p["id"] for p in parts]},total_volume

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    dims={"width":g.uniform(.38,.65),"height":g.uniform(.45,.70),"depth":g.uniform(.06,.16)}
    if family in ("sword","staff"):
        dims["width"]*=.65
    camera={"yaw":g.uniform(-.65,.65),"elevation":g.uniform(.22,.65),"scale":g.uniform(.72,.9)}
    # Only request detail_scale for layouts where it changes geometry.
    scale=g.uniform(.8,1.) if any(p[4] for p in LAYOUTS[family]) else 1.
    src={"operation":"construct_semantic_assembly","family":family,"dimensions":dims,
         "camera":camera,"detail_scale":scale}
    target,vol=construct(family,dims,camera,scale)
    metrics={"parts":len(target["parts"]),"contacts":len(target["contacts"]),
             "opening_probes":len(target["opening_probes_xy"]),"sum_part_volumes":vol}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-assembly-",dir=output.parent))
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
        p.exit(2,f"assembly corpus rejected: {e}\n")

if __name__=="__main__":
    main()
