"""Analytic orthographic four-view proposals, no meshes or transformed PNGs.

The front recipe provides identity and proportions. Depth and limb stance
are *authored parametric priors*, not recovered from a single image.
The legacy renderer is a fixed-order height-field compositor. True
occlusion and capsule projection remain approximations; failures are
reported per view and never hidden by fallback images.
"""
import argparse
from collections import Counter
from copy import deepcopy
import math
from pathlib import Path
import shutil
import tempfile

import numpy as np
from PIL import Image
from . import __version__
from .anatomy import FAMILIES, PARENTS, generate_recipe, assemble, _contact
from .anatomy_rig import extract_rig, wrap
from .character_appearance import appearance, OUTFIT
from .batch import digest,json_bytes
from .directional_batch import DIRECTIONS,JOB,inspect_job,image_keys,semantic_hash
from .render import fields
from .maps import encode

SCHEMA="A7_DIRECTIONAL_PROJECTION_V1"
ELEVATION=math.radians(18)
AXES={"south":(0,1),"east":(1,0),"north":(0,-1),"west":(-1,0)}
# Art-directed stance depth, normalized to frontal torso width.
# Alternating limb depths reveal profiles without duplicating images.
DEPTHS={"torso":(0.,0.),"pelvis":(0.,0.),"neck":(.015,.02),"head":(.02,.035)}
for side,sign in (("left",-1),("right",1)):
    DEPTHS.update({
        side+"_upper_arm":(sign*.085,sign*.14),
        side+"_forearm":(sign*.195,sign*.24),
        side+"_hand":(sign*.285,sign*.305),
        side+"_thigh":(sign*.055,sign*.09),
        side+"_shin":(sign*.125,sign*.16),
        side+"_foot":(sign*.195,sign*.195+.05),
    })

def camera(direction):
    """Rows are horizontal, downward and toward viewer; orthonormal axes."""
    if direction not in AXES:
        raise ValueError("unknown direction")
    s,c=AXES[direction]
    e=ELEVATION
    return np.asarray([[c,0.,-s],[s*math.sin(e),math.cos(e),c*math.sin(e)],
                       [s*math.cos(e),-math.sin(e),c*math.cos(e)]],dtype=np.float64)

def world_parts(body):
    assemble(body)
    # Use a single common character scale; preserve the original front
    # widths, heights, colors and material parameters for every direction.
    scale=body["parts"][0]["primitive"]["rx"]/.245
    result=[]
    for part in body["parts"]:
        p=part["primitive"]
        role=part["id"]
        z0,z1=DEPTHS[role]
        center=np.asarray([*p["center"],z1*scale],dtype=np.float64)
        pivot=np.asarray([*(part["anchor"] if part["parent"] else p["center"]),
                          z0*scale if part["parent"] else z1*scale],dtype=np.float64)
        angle=p["angle"]
        short=np.asarray([math.cos(angle),math.sin(angle),0.])
        long=np.asarray([-math.sin(angle),math.cos(angle),0.])
        if part["parent"]:
            along=float(np.dot(center-pivot,long))
            # Only apply the authored longitudinal tilt when the original
            # local vertical axis has a meaningful lever arm.
            if abs(along)>1e-6:
                long[2]=(center[2]-pivot[2])/along
                long/=np.linalg.norm(long)
        normal=np.cross(short,long)
        basis=np.stack((short,long,normal),axis=1)
        radii=np.asarray([p["rx"],p["ry"],p["depth"]])
        covariance=(basis*radii**2)@basis.T
        result.append((part,center,pivot,covariance))
    return result

def projected_primitive(part,center,pivot,covariance,direction):
    p=deepcopy(part["primitive"])
    cam=camera(direction)
    projected=cam@covariance@cam.T
    # Exact ellipse support covariance for an ellipsoid. For the existing
    # capsule formula this is an explicit fitted bounding approximation.
    eigenvalues,eigenvectors=np.linalg.eigh(projected[:2,:2])
    if not np.isfinite(eigenvalues).all() or eigenvalues[0]<=0:
        raise ValueError("degenerate projected volume")
    major=eigenvectors[:,1]
    # Canonical sign for the local vertical direction (capsule/ellipse
    # are symmetric); prevents arbitrary eigenvector sign flips.
    if major[1]<0 or (major[1]==0 and major[0]<0):
        major=-major
    p.update(center=(cam@center)[:2].tolist(),rx=float(math.sqrt(eigenvalues[0])),
             ry=float(math.sqrt(eigenvalues[1])),
             depth=float(math.sqrt(projected[2,2])),
             angle=wrap(math.atan2(-float(major[0]),float(major[1]))))
    anchor=(cam@pivot)[:2].tolist() if part["parent"] else None
    return {"id":part["id"],"parent":part["parent"],"anchor":anchor,"primitive":p}

def project(body,direction):
    recipe=deepcopy(body)
    recipe["parts"]=[projected_primitive(*p,direction) for p in world_parts(body)]
    # The renderer stays on its declared 2D recipe schema; the direction
    # belongs to the outer view job, not a claim of frontal inference.
    masks={p["id"]:fields(p["primitive"])[1] for p in recipe["parts"]}
    recipe["joints"]=[{"parent":p["parent"],"child":p["id"],
                      "pixel":_contact(p["anchor"],masks[p["parent"]],masks[p["id"]])}
                      for p in recipe["parts"] if p["parent"]]
    _,_,_,_,rgba=assemble(recipe,shaded=True)
    return recipe,rgba

def propose(family,seed,size,review_images=None):
    """One attempt per character. No retry, repair or substituted view."""
    if family not in FAMILIES or type(seed) is not int or type(size) is not int or not 64<=size<=256:
        raise ValueError("invalid projection request")
    cid="p-"+digest(json_bytes([SCHEMA,family,seed,size]))[:32]
    body=generate_recipe(family,seed,size)
    result={"schema":SCHEMA,"character_id":cid,"family":family,"seed":seed,"size":size,
            "source_recipe_sha256":digest(json_bytes(body)),
            "status":"rejected","views":{},"reason":None,
            "job_sha256":None,"art_approved":False,"training_approved":False}
    views={}
    images={}
    keys=set()
    for d in DIRECTIONS:
        try:
            recipe,rgba=project(body,d)
            im=Image.fromarray(rgba)
            k,m,bounds=image_keys(im)
            if k in keys or m in keys:
                raise ValueError("duplicate or mirrored projection")
            rig=extract_rig(recipe)
            views[d]={"rig":rig,"rigSha256":digest(json_bytes(rig)),
                      "pose":{"schema":"A7_ANATOMY_POSE_V1","rotations":{}},
                      "appearance":appearance(recipe),
                      "outfit":{"schema":OUTFIT,"wardrobe":{},"equipment":[]}}
            keys.update((k,m))
            images[d]=rgba
            if review_images is not None:
                review_images[d]=rgba
            result["views"][d]={"status":"review_required","bounds":bounds,
                                "rgba_sha256":digest(rgba.tobytes()),"reason":None}
        except (ValueError,FloatingPointError,np.linalg.LinAlgError) as exc:
            result["views"][d]={"status":"rejected","reason":str(exc)}
    if len(views)!=4:
        result["reason"]="one_or_more_projections_rejected"
        return result,None,None
    # Shared anchor denotes the canvas baseline, not a solved foot contact.
    job={"contract":JOB,"characterId":cid,"canvas":size,
         "anchor":[size//2,round(.93*(size-1))],"views":views}
    try:
        inspect_job(job)
    except ValueError as exc:
        result["reason"]=str(exc)
        return result,None,None
    result.update(status="review_required",job_sha256=semantic_hash(job))
    sheet=np.concatenate([images[d] for d in DIRECTIONS],axis=0)
    return result,job,sheet

def generate(output,count,seed,size=96,previews=False):
    if (type(count) is not int or count<1 or type(seed) is not int or type(size) is not int
            or not 64<=size<=256 or type(previews) is not bool):
        raise ValueError("invalid projection batch")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-projection-",dir=output.parent))
    reasons=Counter()
    accepted=Counter()
    attempted=Counter()
    manifest_hash=__import__("hashlib").sha256()
    diagnostics_hash=__import__("hashlib").sha256()
    families=tuple(FAMILIES)
    try:
        if previews:
            (stage/"previews").mkdir()
        with (stage/"jobs.jsonl").open("wb") as jobs,(stage/"diagnostics.jsonl").open("wb") as diagnostics:
            for i in range(count):
                f=families[i%len(families)]
                local=int(digest(json_bytes([SCHEMA,seed,i,f]))[:16],16)
                attempted[f]+=1
                try:
                    report,job,sheet=propose(f,local,size)
                except ValueError as exc:
                    report={"schema":SCHEMA,"family":f,"seed":local,"size":size,"status":"rejected",
                            "reason":str(exc),"views":{},"art_approved":False,"training_approved":False}
                    job=sheet=None
                report["index"]=i
                if job is None:
                    reasons[report["reason"]]+=1
                    for d,v in report["views"].items():
                        if v["status"]=="rejected":
                            reasons[d+": "+v["reason"]]+=1
                else:
                    accepted[f]+=1
                    raw=json_bytes(job)+b"\n"
                    jobs.write(raw)
                    manifest_hash.update(raw)
                    if previews:
                        name="previews/"+job["characterId"]+".png"
                        png=encode(sheet)
                        (stage/name).write_bytes(png)
                        report["preview"]={"path":name,"sha256":digest(png)}
                raw=json_bytes(report)+b"\n"
                diagnostics.write(raw)
                diagnostics_hash.update(raw)
        n=sum(accepted.values())
        report={"schema":SCHEMA,"generator":__version__,"projection":"orthographic_authored_depth_prior",
                "elevation_degrees":18,"seed":seed,"size":size,"attempted":count,
                "accepted":n,"rejected":count-n,"accepted_views":4*n,
                "attempted_by_family":dict(attempted),"accepted_by_family":dict(accepted),
                "reasons":dict(reasons),"jobs_sha256":manifest_hash.hexdigest(),
                "diagnostics_sha256":diagnostics_hash.hexdigest(),
                "all_splits_present":all(any(accepted[f] for f,s in FAMILIES.items() if s==split)
                                         for split in ("train","validation","test")),
                "art_approved":False,"training_approved":False}
        (stage/"projection.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    import json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True)
    p.add_argument("--count",type=int,required=True)
    p.add_argument("--seed",type=int,default=729)
    p.add_argument("--size",type=int,default=96)
    p.add_argument("--previews",action="store_true")
    a=p.parse_args()
    try:
        report=generate(a.output,a.count,a.seed,a.size,a.previews)
        print(json.dumps(report,allow_nan=False))
        return 0 if report["accepted"] else 3
    except (ValueError,OSError,KeyError,TypeError) as exc:
        p.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    raise SystemExit(main())
