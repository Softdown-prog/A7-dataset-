"""Original closed cubic contours attached to planar skeletons; no raster."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from .foundation_geometry import canonical,digest,require,FLAGS,SPLITS
from . import geometry_articulation as rig

SCHEMA="A7_ANATOMICAL_CONTOUR_CORPUS_V1"
ROW="A7_ANATOMICAL_CONTOUR_SAMPLE_V1"
REQUEST="A7_ANATOMICAL_CONTOUR_REQUEST_V1"
TARGET="A7_ARTICULATED_CONTOURS_V1"
FAMILIES=rig.FAMILIES
K=4*(math.sqrt(2)-1)/3
EPS=1e-9

def config(spec):
    require(isinstance(spec,dict) and spec.get("schema")==REQUEST,"invalid contour request")
    rig.config({**spec,"schema":rig.REQUEST})
    return spec

def add(p,v,s):
    return [p[0]+v[0]*s,p[1]+v[1]*s]

def direction(a,b):
    length=math.dist(a,b)
    require(length>EPS,"zero bone")
    return [(b[0]-a[0])/length,(b[1]-a[1])/length],length

def cubic(c1,c2,end):
    return {"op":"bezierCurveTo","args":[*c1,*c2,*end]}

def program(commands):
    require(commands[0]["op"]=="moveTo" and commands[-1]["op"]=="closePath",
            "open contour")
    require(all(math.isfinite(v) and .01<=v<=.99
                for c in commands for v in c["args"]),"clipped control hull")
    require(math.dist(commands[0]["args"],commands[-2]["args"][-2:])<EPS,
            "unclosed cubic loop")
    return {"schema":"A7_CANVAS_GEOMETRY_V1","coordinates":"normalized_xy_y_down",
            "commands":commands}

def quarter(center,u,v,r):
    start=add(center,u,r);end=add(center,v,r)
    return cubic(add(start,v,K*r),add(end,u,K*r),end)

def disk(center,r):
    require(r>EPS,"invalid radius")
    axes=[[1,0],[0,1],[-1,0],[0,-1]]
    return program([{"op":"moveTo","args":add(center,axes[0],r)}]+
                   [quarter(center,axes[i],axes[(i+1)%4],r) for i in range(4)]+
                   [{"op":"closePath","args":[]}])

def tube(a,b,ra,rb):
    """Two monotone tapered sides and four cubic quarter-circle caps."""
    t,length=direction(a,b);n=[-t[1],t[0]]
    require(EPS<min(ra,rb) and max(ra,rb)<length*.5,"invalid tube radii")
    mt=[-t[0],-t[1]];mn=[-n[0],-n[1]]
    a0=add(a,n,ra);b0=add(b,n,rb)
    a1=add(a,mn,ra);b1=add(b,mn,rb)
    # Axial coordinate is linear; side width is smoothstep(ra,rb).
    # Positive widths and opposite cap half-spaces avoid self-crossing
    # within a tube, not between separate parts.
    return program([{"op":"moveTo","args":a0},
        cubic(add(a0,t,length/3),add(b0,mt,length/3),b0),
        quarter(b,n,t,rb),quarter(b,t,mn,rb),
        cubic(add(b1,mt,length/3),add(a1,t,length/3),a1),
        quarter(a,mn,mt,ra),quarter(a,mt,n,ra),
        {"op":"closePath","args":[]}])

def skin(joints,bones,radii):
    parts=[]
    for bone in bones:
        p,j=bone["parent"],bone["id"]
        parts.append({"id":"bone:"+j,"kind":"bone_tube","joint_ids":[p,j],
                      "program":tube(joints[p],joints[j],radii[p],radii[j])})
    for j,center in joints.items():
        parts.append({"id":"joint:"+j,"kind":"joint_disk","joint_ids":[j],
                      "program":disk(center,radii[j])})
    return parts

def construct(family,scale,proportions,pose,widths):
    skeleton=rig.construct(family,scale,proportions,pose)
    rest=skeleton["rest_joints_xy"];posed=skeleton["posed_joints_xy"];bones=skeleton["bones"]
    require(isinstance(widths,dict) and set(widths)==set(rest)
            and all(rig.number(v,.18,.34) for v in widths.values()),"invalid width multipliers")
    incident={j:[] for j in rest}
    for b in bones:
        for j in (b["id"],b["parent"]):
            incident[j].append(b["length"])
    radii={j:min(incident[j])*widths[j] for j in rest}
    rest_parts=skin(rest,bones,radii);posed_parts=skin(posed,bones,radii)
    contacts=[{"tube":"bone:"+b["id"],"joint":"joint:"+j,"anchor_xy":posed[j]}
              for b in bones for j in (b["parent"],b["id"])]
    return {"schema":TARGET,"skeleton":skeleton,"joint_radii":radii,
            "rest_parts":rest_parts,"posed_parts":posed_parts,"posed_contacts":contacts,
            "composition":"separate_filled_paths_union_intent_no_boolean_outline",
            "scope":"planar_schematic_skin_no_collision_or_visibility"}

def make(family,group,index):
    require(family in FAMILIES and type(group) is int and type(index) is int and index>=0,"invalid lesson")
    g=random.Random(int(digest(canonical([SCHEMA,family,group,index]))[:16],16))
    ids=[j[0] for j in rig.LAYOUTS[family]]
    scale=g.uniform(.34,.43)
    proportions={j:g.uniform(.9,1.1) for j in ids[1:]}
    pose={j:g.uniform(-.18,.18) for j in ids[1:]}
    widths={j:g.uniform(.18,.34) for j in ids}
    src={"operation":"construct_articulated_contours","family":family,"scale":scale,
         "bone_length_multipliers":proportions,"joint_delta_rad":pose,"joint_width_multipliers":widths}
    target=construct(family,scale,proportions,pose,widths)
    metrics={"bones":len(target["skeleton"]["bones"]),"closed_parts":len(target["posed_parts"]),
             "contacts":len(target["posed_contacts"]),
             "posed_cubics":sum(c["op"]=="bezierCurveTo" for p in target["posed_parts"]
                                for c in p["program"]["commands"])}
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
    stage=Path(tempfile.mkdtemp(prefix=".a7-contour-",dir=output.parent))
    seen=set();inputs=set();parts={}
    try:
        for split in SPLITS:
            h=hashlib.sha256();n=0
            with (stage/(split+".jsonl")).open("wb") as f:
                for row in rows(spec,split):
                    key=row["sample_id"];src=digest(canonical(row["input"]))
                    require(key not in seen and src not in inputs,"duplicate contour or input")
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
            require(row["sample_id"] not in seen,"duplicate contour")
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
        p.exit(2,f"contour corpus rejected: {e}\n")

if __name__=="__main__":
    main()
