"""Group independently authored directional jobs into an original review corpus.

The renderer is the explicitly pinned Asset Forge executor, not a new view
synthesis algorithm. No image transformations are used to create a view.
"""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image,ImageOps
from . import __version__
from .anatomy import FAMILIES
from .anatomy_rig import forward_kinematics
from .anatomy_inference import strict_json
from .audit import read_small,MAX_FILE
from .batch import digest,json_bytes

SCHEMA="A7_DIRECTIONAL_BATCH_V1"
ROW="A7_DIRECTIONAL_CHARACTER_V1"
JOB="A7_CHARACTER_VIEWS_JOB_V1"
RESULT="A7_CHARACTER_VIEWS_V1"
DIRECTIONS=("south","east","north","west")
ASSET_REVISION="c7eb8dc4f5536dabe377cddaf84e60771fc18eff"
RENDER_REVISION="9f27cd70ac0d74fd352592f4e7908f6cc927b2bc"
ID=re.compile(r"[A-Za-z0-9_-]{1,64}")

def semantic_hash(value):
    # Asset Forge uses UTF-8 semantic hashes for jobs/receipts, ASCII for rigs.
    return digest(json.dumps(value,ensure_ascii=False,sort_keys=True,
                             separators=(",",":"),allow_nan=False).encode("utf-8"))

def inspect_job(job):
    if (not isinstance(job,dict) or set(job)!={"contract","characterId","canvas","anchor","views"}
            or job["contract"]!=JOB or not isinstance(job["characterId"],str)
            or not ID.fullmatch(job["characterId"])):
        raise ValueError("invalid directional job")
    n=job["canvas"]
    if (type(n) is not int or not 64<=n<=256 or not isinstance(job["anchor"],list)
            or len(job["anchor"])!=2 or any(type(x) is not int or not 0<=x<n for x in job["anchor"])
            or not isinstance(job["views"],dict) or set(job["views"])!=set(DIRECTIONS)):
        raise ValueError("four explicit projections and a common canvas/anchor required")
    family=None
    equipment=None
    rig_ids=set()
    geometry=set()
    for d in DIRECTIONS:
        v=job["views"][d]
        if (not isinstance(v,dict) or set(v)!={"rig","rigSha256","pose","appearance","outfit"}
                or v["rigSha256"]!=digest(json_bytes(v["rig"]))
                or v["pose"].get("schema")!="A7_ANATOMY_POSE_V1"
                or set(v["pose"])!={"schema","rotations"}
                or v["appearance"].get("schema")!="A7_ANATOMY_APPEARANCE_V1"
                or v["outfit"].get("schema")!="A7_CHARACTER_OUTFIT_V1"):
            raise ValueError("invalid directional contracts")
        frames=forward_kinematics(v["rig"],v["pose"]["rotations"])
        attrs=v["rig"]["condition"]
        eq=sorted((i["id"],i["bone"]) for i in v["outfit"]["equipment"])
        if attrs["canvas"]!=n:
            raise ValueError("directional canvas changed")
        if family is None:
            family,equipment=attrs["category"],eq
        elif family!=attrs["category"] or equipment!=eq:
            raise ValueError("character or equipment identity changed")
        # A mere translation or recolor is not distinct geometry. Use
        # screen-space relative frames rounded only for this duplicate gate.
        origin=frames["torso"]["pivot"]
        signature={k:[*[round(a-b,9) for a,b in zip(f["pivot"],origin)],
                      *[round(a-b,9) for a,b in zip(f["center"],origin)],
                      round(f["angle"],9),*[round(x,9) for x in f["radii"]],round(f["depth"],9)]
                   for k,f in frames.items()}
        key=digest(json_bytes(signature))
        if key in geometry:
            raise ValueError("repeated directional geometry")
        geometry.add(key)
        rig_ids.add(v["rigSha256"])
    return family,rig_ids

def image(raw,size):
    with Image.open(BytesIO(raw)) as im:
        if im.format!="PNG" or im.mode!="RGBA" or im.size!=size:
            raise ValueError("invalid directional PNG")
        im.load()
        return im.copy()

def image_keys(im):
    b=im.getchannel("A").getbbox()
    if not b or b[0]==0 or b[1]==0 or b[2]==im.width or b[3]==im.height:
        raise ValueError("empty or clipped directional PNG")
    # The mirror is exclusively a duplicate-detection signature.
    crop=im.crop(b)
    def key(x):
        return digest(json_bytes(list(x.size))+x.tobytes())
    return key(crop),key(ImageOps.mirror(crop)),list(b)

def local_file(root,relative):
    p=root/relative
    if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError("invalid renderer artifact")
    return read_small(p)

def inspect_render(job,folder):
    report=strict_json(local_file(folder,"views.json"))
    expected=semantic_hash(job)
    if (report.get("contract")!=RESULT or report.get("jobSha256")!=expected
            or report.get("resultSha256")!=semantic_hash({k:v for k,v in report.items() if k!="resultSha256"})
            or report.get("characterId")!=job["characterId"] or report.get("canvas")!=job["canvas"]
            or report.get("anchor")!=job["anchor"] or report.get("directionOrder")!=list(DIRECTIONS)
            or report.get("status")!="review_required" or report.get("validViews")!=4
            or report.get("collisions")!=[] or set(report.get("views",{}))!=set(DIRECTIONS)
            or report.get("projectionMode")!="independently_authored_2d"
            or any(report.get(k) is not False for k in ("neuralMultiView","mirroringUsedForGeneration",
                     "targetUsed","trainingEligible","artApproved","runtimePromotion"))):
        raise ValueError("renderer did not validate four independent views")
    n=job["canvas"]
    sheet_raw=local_file(folder,"spritesheet.png")
    sheet=image(sheet_raw,(n,4*n))
    if digest(sheet_raw)!=report["sheetSha256"]:
        raise ValueError("sheet hash mismatch")
    expected_layout=[{"direction":d,"frame":[0,i*n,n,n],"anchor":job["anchor"]} for i,d in enumerate(DIRECTIONS)]
    if report.get("sheetLayout")!=expected_layout:
        raise ValueError("sheet layout mismatch")
    raws={}
    keys=set()
    for i,d in enumerate(DIRECTIONS):
        raw=local_file(folder,d+"/view.png")
        im=image(raw,(n,n))
        key,mirror,bounds=image_keys(im)
        r=report["views"][d]
        if (r.get("status")!="review_required" or r.get("reason") is not None
                or r.get("authoringSha256")!=digest(json_bytes(job["views"][d]))
                or r.get("rgbaSha256")!=digest(im.tobytes()) or r.get("bounds")!=bounds
                or sheet.crop((0,i*n,n,(i+1)*n)).tobytes()!=im.tobytes()):
            raise ValueError("directional image/receipt mismatch")
        receipt=strict_json(local_file(folder,d+"/outfit-handoff.json"))
        v=job["views"][d]
        if (receipt.get("contract")!="A7_CHARACTER_OUTFIT_HANDOFF_V1"
                or receipt.get("status")!="review_required" or receipt.get("geometryPreserved") is not True
                or receipt.get("resultSha256")!=r.get("outfitHandoffSha256")
                or receipt.get("resultSha256")!=semantic_hash({k:x for k,x in receipt.items() if k!="resultSha256"})
                or receipt.get("rigSha256")!=v["rigSha256"]
                or receipt.get("outfitSha256")!=digest(json_bytes(v["outfit"]))
                or receipt.get("candidatePngSha256")!=digest(raw)
                or any(receipt.get(k) is not False for k in ("targetUsed","trainingEligible","artApproved","runtimePromotion"))):
            raise ValueError("directional outfit receipt mismatch")
        if key in keys or mirror in keys:
            raise ValueError("duplicate or mirrored view")
        keys.add(key)
        keys.add(mirror)
        raws[d]=raw
    return report,raws,sheet_raw,keys

def checkout(path,revision):
    p=Path(path).resolve(strict=True)
    def git(*args):
        return subprocess.check_output(["git","-C",str(p),*args],text=True).strip()
    if Path(git("rev-parse","--show-toplevel")).resolve()!=p or git("rev-parse","HEAD")!=revision or git("status","--porcelain","--untracked-files=all"):
        raise ValueError("renderer requires exact clean checkout: "+revision)
    return p

def renderer(asset_checkout,dataset_checkout):
    a=checkout(asset_checkout,ASSET_REVISION)
    d=checkout(dataset_checkout,RENDER_REVISION)
    source=a/"tools/visitor_forge_2d/src"
    script="import sys,runpy;sys.path.insert(0,sys.argv.pop(1));runpy.run_module('visitor_forge_2d.dataset_character_views',run_name='__main__')"
    def run(job,folder):
        checkout(a,ASSET_REVISION)
        checkout(d,RENDER_REVISION)
        request=folder.parent/"request.json"
        request.write_bytes(json_bytes(job)+b"\n")
        subprocess.run([sys.executable,"-I","-B","-c",script,str(source),"--job",str(request),
                        "--job-sha",semantic_hash(job),"--dataset-checkout",str(d),"--output",str(folder)],
                       check=True,cwd=a)
        checkout(a,ASSET_REVISION)
        checkout(d,RENDER_REVISION)
    return run

def build(manifest,output,run,recipes_only=False,progress=None):
    """Each JSONL line is one original authored job, grouped by character/family."""
    if type(recipes_only) is not bool:
        raise ValueError("invalid recipes-only")
    output=Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-directional-",dir=output.parent))
    splits=("train","validation","test")
    hashes={s:sha256() for s in splits}
    counts=Counter()
    families={s:Counter() for s in splits}
    identities=set()
    rig_splits={}
    raster_keys=set()
    input_hash=sha256()
    try:
        with ExitStack() as stack:
            streams={s:stack.enter_context((stage/(s+".jsonl")).open("wb")) for s in splits}
            source=stack.enter_context(Path(manifest).open("rb"))
            while line:=source.readline(MAX_FILE+1):
                if len(line)>MAX_FILE:
                    raise ValueError("directional authoring record exceeds format budget")
                input_hash.update(line)
                job=strict_json(line)
                family,rigs=inspect_job(job)
                split=FAMILIES[family]
                cid=job["characterId"]
                if cid in identities or any(rig_splits.get(r,split)!=split for r in rigs):
                    raise ValueError("character duplicate or cross-split rig")
                identities.add(cid)
                rig_splits.update({r:split for r in rigs})
                with tempfile.TemporaryDirectory(prefix=".render-",dir=stage) as tmp:
                    folder=Path(tmp)/"output"
                    run(job,folder)
                    report,raws,sheet,keys=inspect_render(job,folder)
                    if keys&raster_keys:
                        raise ValueError("duplicate or mirrored raster across characters")
                    raster_keys.update(keys)
                    assets={}
                    if not recipes_only:
                        dest=stage/"characters"/cid
                        dest.mkdir(parents=True)
                        for name,raw in {**{d+".png":v for d,v in raws.items()},"spritesheet.png":sheet}.items():
                            path=dest/name
                            path.write_bytes(raw)
                            assets[name]={"path":path.relative_to(stage).as_posix(),"sha256":digest(raw)}
                    row={"schema":ROW,"sample_id":semantic_hash(job),"character_id":cid,"split":split,
                         "input":{"kind":"character_views","family":family,"canvas":job["canvas"]},
                         "target":job,"render_receipt":report,"assets":assets,
                         "provenance":{"source":"explicit_original_authoring","asset_revision":ASSET_REVISION,
                                       "render_revision":RENDER_REVISION},
                         "training_approved":False,"art_approved":False}
                    raw=json_bytes(row)+b"\n"
                    streams[split].write(raw)
                    hashes[split].update(raw)
                counts[split]+=1
                families[split][family]+=1
                if progress is not None:
                    progress(sum(counts.values()))
        if not identities:
            raise ValueError("empty directional manifest")
        report={"schema":SCHEMA,"generator":__version__,"input_sha256":input_hash.hexdigest(),
                "count":len(identities),"views":4*len(identities),"recipes_only":recipes_only,
                "direction_order":list(DIRECTIONS),"evaluation":"held_out_proportion_families",
                "splits":{s:{"count":counts[s],"view_count":4*counts[s],"families":dict(families[s]),
                             "sha256":hashes[s].hexdigest()} for s in splits},
                "all_splits_present":all(counts[s]>0 for s in splits),
                "asset_revision":ASSET_REVISION,"render_revision":RENDER_REVISION,
                "training_approved":False,"art_approved":False}
        (stage/"batch.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("manifest","output","asset-checkout","dataset-checkout"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--recipes-only",action="store_true")
    a=p.parse_args()
    try:
        print(json.dumps(build(a.manifest,a.output,renderer(a.asset_checkout,a.dataset_checkout),a.recipes_only)))
    except (ValueError,TypeError,KeyError,AttributeError,OSError,subprocess.SubprocessError) as exc:
        p.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
