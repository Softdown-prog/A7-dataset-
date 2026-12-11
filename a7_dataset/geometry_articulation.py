"""Original planar articulated skeleton lessons; no raster or physical simulation."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical,digest,require,FLAGS,SPLITS

SCHEMA="A7_ARTICULATION_CORPUS_V1"
ROW="A7_ARTICULATION_SAMPLE_V1"
REQUEST="A7_ARTICULATION_REQUEST_V1"
TARGET="A7_PLANAR_ARTICULATION_V1"
EPS=1e-9

# Each tuple: joint ID, parent ID, rest position in authoring units (y down).
# Left/right are schematic branches in one plane, not camera views.
def chain(prefix,parent,points):
    out=[]
    for i,(x,y) in enumerate(points):
        name=f"{prefix}_{i+1}"
        out.append((name,parent,x,y))
        parent=name
    return tuple(out)

def biped(w,leg,arm):
    return (("root",None,0,0),("chest","root",0,-22),("head","chest",0,-39))+(
        chain("arm_left","chest",[(-w,-21),(-w-arm,-7),(-w-arm-3,7)])+
        chain("arm_right","chest",[(w,-21),(w+arm,-7),(w+arm+3,7)])+
        chain("leg_left","root",[(-w*.45,6),(-w*.6,leg*.55),(-w*.8,leg)])+
        chain("leg_right","root",[(w*.45,6),(w*.6,leg*.55),(w*.8,leg)]))

def quadruped():
    return (("root",None,0,0),("shoulder","root",23,-3),("head","shoulder",37,-14),
            ("hip","root",-22,0))+(
        chain("fore_near","shoulder",[(21,13),(25,25),(28,35)])+
        chain("fore_far","shoulder",[(30,12),(34,22),(35,31)])+
        chain("hind_near","hip",[(-28,12),(-21,23),(-28,35)])+
        chain("hind_far","hip",[(-35,10),(-28,20),(-34,30)])+
        chain("tail","hip",[(-38,-5),(-48,-13)]))

def wings(parent):
    return (chain("wing_left",parent,[(-15,-26),(-35,-40),(-49,-28)])+
            chain("wing_right",parent,[(15,-26),(35,-40),(49,-28)]))

def many_legs(n):
    root=(("root",None,0,0),("head","root",0,-15))
    for i in range(n):
        y=-12+i*24/max(1,n-1)
        for side,sgn in (("left",-1),("right",1)):
            root+=chain(f"leg_{side}_{i+1}","root",
                        [(sgn*12,y),(sgn*24,y+6),(sgn*35,y+12)])
    return root

LAYOUTS={
    "humanoid":biped(10,43,12),
    "heavy_humanoid":biped(16,34,16),
    "quadruped":quadruped(),
    "winged_biped":biped(10,37,10)+wings("chest"),
    "winged_quadruped":quadruped()+wings("root"),
    "serpent":(("root",None,0,0),("head","root",10,-7))+
        chain("body","root",[(-8,5),(-17,9),(-26,5),(-35,-3),(-44,-4),(-51,2)]),
    "arachnid":many_legs(4),
    "insect":many_legs(3),
    "hydra":(("root",None,0,0),("body","root",0,-9))+
        chain("neck_left","body",[(-12,-17),(-23,-27),(-27,-40)])+
        chain("neck_center","body",[(0,-20),(0,-32),(0,-45)])+
        chain("neck_right","body",[(12,-17),(23,-27),(27,-40)])+
        chain("tail","root",[(12,8),(27,12),(40,5)]),
    "fish":(("root",None,0,0),("head","root",22,-2))+
        chain("tail","root",[(-14,0),(-29,2),(-43,0)])+
        chain("dorsal","root",[(-4,-13),(-15,-22)])+
        chain("ventral","root",[(4,13),(-7,21)]),
}
FAMILIES=tuple(LAYOUTS)

def config(spec):
    require(isinstance(spec,dict) and set(spec)=={"schema","train_seeds","validation_seeds","per_family_per_seed"}
            and spec["schema"]==REQUEST,"invalid articulation request")
    for k in ("train_seeds","validation_seeds"):
        v=spec[k]
        require(isinstance(v,list) and v and all(type(s) is int for s in v)
                and len(set(v))==len(v),"invalid seed groups")
    require(not set(spec["train_seeds"])&set(spec["validation_seeds"]),"seed overlap")
    require(type(spec["per_family_per_seed"]) is int and spec["per_family_per_seed"]>0,"invalid count")
    return spec

def number(x,lo,hi):
    return type(x) in (int,float) and math.isfinite(x) and lo<=x<=hi

def construct(family,scale,proportions,pose):
    require(family in LAYOUTS and number(scale,.34,.45),"invalid skeleton request")
    layout=LAYOUTS[family]
    ids={j[0] for j in layout[1:]}
    require(set(proportions)==ids and set(pose)==ids,"joint keys mismatch")
    require(all(number(v,.9,1.1) for v in proportions.values()),"invalid proportion")
    require(all(number(v,-.18,.18) for v in pose.values()),"pose outside limits")
    raw={};rest={};posed={};rest_angles={};posed_angles={};bones=[]
    for joint,parent,x,y in layout:
        require(joint not in raw and (parent in raw if parent else not raw),"invalid topology")
        raw[joint]=(x,y)
        if parent is None:
            rest[joint]=posed[joint]=[.5,.5]
            rest_angles[joint]=posed_angles[joint]=0.
            continue
        px,py=raw[parent]
        angle=math.atan2(y-py,x-px)
        length=math.hypot(x-px,y-py)*scale*proportions[joint]/100
        require(length>EPS,"zero bone")
        local=math.atan2(math.sin(angle-rest_angles[parent]),math.cos(angle-rest_angles[parent]))
        rest_angles[joint]=angle
        posed_angles[joint]=posed_angles[parent]+local+pose[joint]
        for positions,theta in ((rest,angle),(posed,posed_angles[joint])):
            a=positions[parent]
            positions[joint]=[a[0]+length*math.cos(theta),a[1]+length*math.sin(theta)]
            require(all(.01<=v<=.99 for v in positions[joint]),"clipped skeleton")
            require(math.isclose(math.dist(a,positions[joint]),length,abs_tol=EPS),"length drift")
        bones.append({"id":joint,"parent":parent,"length":length,
                      "rest_local_angle":local,"pose_local_angle":local+pose[joint],
                      "delta_limit_rad":[-.18,.18]})
    commands=[]
    for b in bones:
        commands.extend([{"op":"moveTo","args":posed[b["parent"]]},
                         {"op":"lineTo","args":posed[b["id"]]}])
    return {"schema":TARGET,"root":"root","rest_joints_xy":rest,"posed_joints_xy":posed,
            "bones":bones,"pose_program":{"schema":"A7_CANVAS_GEOMETRY_V1",
            "coordinates":"normalized_xy_y_down","commands":commands},
            "scope":"planar_forward_kinematics_no_skin_or_collision"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    ids=[j[0] for j in LAYOUTS[family][1:]]
    scale=g.uniform(.34,.45)
    proportions={j:g.uniform(.9,1.1) for j in ids}
    pose={j:g.uniform(-.18,.18) for j in ids}
    src={"operation":"pose_planar_skeleton","family":family,"scale":scale,
         "bone_length_multipliers":proportions,"joint_delta_rad":pose}
    target=construct(family,scale,proportions,pose)
    metrics={"bones":len(target["bones"]),"joints":len(target["posed_joints_xy"]),
             "max_length_error":max(abs(math.dist(target["posed_joints_xy"][b["parent"]],
             target["posed_joints_xy"][b["id"]])-b["length"]) for b in target["bones"])}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-articulation-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate articulation or input")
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
            require(row["sample_id"] not in seen,"duplicate articulation")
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
        p.exit(2,f"articulation corpus rejected: {e}\n")

if __name__=="__main__":
    main()
