"""Explicit local dataset and training operations; no background worker or deploy hook."""
import argparse
from hashlib import sha256
import importlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone

from . import __version__
from .audit import read_small
from .batch import generate as generate_geometry, digest, json_bytes
from .anatomy_batch import generate as generate_anatomy
from .supervised import export_supervised
from .appearance_batch import generate as generate_appearance, SCHEDULE as APPEARANCE_SCHEDULE

DATASET_SCHEMA="A7_MANAGED_DATASET_V1"
RUN_SCHEMA="A7_MANAGED_TRAINING_V1"
SPLITS=("train","validation","test")
PROFILES={"primitive":("extended",),"object":("objects-v2","objects-diverse-v1"),
          "anatomy":("anatomy-v1",),"appearance":("appearance-v1",)}
TRAINERS={"primitive":("experiments.primitive_pilot","A7_PRIMITIVE_MLP_V1"),
          "object":("experiments.object_pilot","A7_OBJECT_MLP_V1"),
          "anatomy":("experiments.anatomy_pilot","A7_ANATOMY_MLP_V1"),
          "appearance":("experiments.appearance_pilot","A7_APPEARANCE_MLP_V1")}
BATCH_KINDS={"anatomy","appearance"}

def code_revision():
    """Only report a commit for a clean local source tree. Installed packages may lack Git."""
    root = Path(__file__).resolve().parents[1]
    if not (root/".git").exists():
        return None
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args],
            stderr=subprocess.DEVNULL, timeout=3, text=True).strip()
    try:
        sha = git("rev-parse", "--verify", "HEAD")
        if (re.fullmatch(r"[a-f0-9]{40}", sha)
                and not git("status", "--porcelain", "--untracked-files=all", "--",
                            "a7_dataset", "experiments", "requirements*.txt")):
            return sha
    except (OSError, subprocess.SubprocessError, UnicodeError):
        pass
    return None


def timestamp():
    return datetime.now(timezone.utc).isoformat()

def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}",value):
        raise ValueError("invalid catalog identifier")
    return value

def directory(root,kind,name):
    root=Path(root).resolve()
    parent=root/kind
    if parent.is_symlink():
        raise ValueError("catalog parent must not be a symlink")
    path=parent/identifier(name)
    if path.is_symlink():
        raise ValueError("catalog entry must not be a symlink")
    return path

def read_json(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or invalid catalog file: "+str(path))
    return json.loads(read_small(path))

def write_json(path,value):
    with path.open("xb") as stream:
        stream.write(json_bytes(value)+b"\n")

def hash_file(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or invalid payload: "+str(path))
    h=sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def publish(stage,dest):
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    stage.rename(dest)

def generate_dataset(root,name,kind,profile=None,seed=729,size=96,
                     count=None,train_count=None,validation_count=None,test_count=None,
                     recipes_only=False,materials=False,progress=None):
    if kind not in PROFILES:
        raise ValueError("unknown dataset kind")
    profile=profile or PROFILES[kind][0]
    if profile not in PROFILES[kind]:
        raise ValueError("profile does not match dataset kind")
    if type(seed) is not int or type(size) is not int or type(recipes_only) is not bool or type(materials) is not bool:
        raise ValueError("invalid generation configuration")
    counts=dict(zip(SPLITS,(train_count,validation_count,test_count)))
    if kind in BATCH_KINDS:
        minimum=5 if kind=="anatomy" else len(APPEARANCE_SCHEDULE)
        if type(count) is not int or count<minimum or any(v is not None for v in counts.values()) or materials:
            raise ValueError(kind+" requires --count; materials are built in")
    elif count is not None or any(type(v) is not int or v<1 for v in counts.values()) or (materials and kind!="primitive"):
        raise ValueError("geometry requires three positive split candidate counts")
    dest=directory(root,"datasets",name)
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".generating-",dir=dest.parent))
    started=timestamp()
    try:
        if kind in BATCH_KINDS:
            payload=stage/"batch"
            phase="generate:"+kind
            if progress is not None:
                progress(phase,0,count)
            generator=generate_anatomy if kind=="anatomy" else generate_appearance
            meta=generator(payload,count,seed,size,recipes_only,
                           progress=None if progress is None else lambda n,t:progress(phase,n,t))
            metadata="batch.json"
            seeds={"batch":seed}
        else:
            groups={}
            seeds={s:seed+i for i,s in enumerate(SPLITS)}
            for s in SPLITS:
                p=stage/"batches"/s
                if progress is not None:
                    progress("generate:"+s,0,counts[s])
                generate_geometry(p,counts[s],seeds[s],size,recipes_only,
                                  not recipes_only,profile,materials,
                                  progress=None if progress is None else lambda n,t:progress("generate:"+s,n,t))
                groups[s]=[p]
            payload=stage/"corpus"
            if progress is not None:
                progress("export",0,None)
            meta=export_supervised([],payload,groups)
            metadata="corpus.json"
        record={"schema":DATASET_SCHEMA,"id":name,"kind":kind,"profile":profile,
                "generator":__version__,"started_at":started,"completed_at":timestamp(),
                "status":"ready","configuration":{"seed":seed,"seeds":seeds,"size":size,
                "count":count,"candidate_counts":counts if kind not in BATCH_KINDS else None,
                "recipes_only":recipes_only,"materials":materials},
                "payload":payload.name,"metadata":metadata,"metadata_sha256":hash_file(payload/metadata),
                "evaluation":meta["evaluation"],"splits":meta["splits"],
                "art_approved":False,"training_approved":False}
        write_json(stage/"dataset.json",record)
        publish(stage,dest)
        return record
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def load_dataset(root,name):
    path=directory(root,"datasets",name)
    record=read_json(path/"dataset.json")
    kind=record.get("kind")
    if (record.get("schema")!=DATASET_SCHEMA or record.get("id")!=name
            or record.get("status")!="ready" or kind not in PROFILES
            or record.get("profile") not in PROFILES[kind]):
        raise ValueError("invalid dataset catalog record")
    payload,metadata=("batch","batch.json") if kind in BATCH_KINDS else ("corpus","corpus.json")
    if record.get("payload")!=payload or record.get("metadata")!=metadata:
        raise ValueError("invalid dataset payload")
    p=path/payload
    if p.is_symlink():
        raise ValueError("invalid dataset directory")
    if hash_file(p/metadata)!=record["metadata_sha256"]:
        raise ValueError("dataset metadata hash mismatch")
    meta=read_json(p/metadata)
    if meta["splits"]!=record["splits"] or meta["evaluation"]!=record["evaluation"]:
        raise ValueError("dataset metadata differs from catalog")
    return path,record,p

def train_dataset(root,dataset,run,epochs=25,batch_size=64,seed=729,threads=None,progress=None):
    if (type(epochs) is not int or epochs<1 or type(batch_size) is not int or batch_size<1
            or type(seed) is not int or not 0<=seed<2**32
            or (threads is not None and (type(threads) is not int or threads<1))):
        raise ValueError("invalid training configuration")
    dest=directory(root,"runs",run)
    if dest.exists():
        raise FileExistsError(dest)
    path,data,payload=load_dataset(root,dataset)
    revision=code_revision()
    source_hash=hash_file(path/"dataset.json")
    # Training never opens test.jsonl or any test image.
    expected={s:data["splits"][s]["sha256"] for s in ("train","validation")}
    for s,checksum in expected.items():
        if hash_file(payload/(s+".jsonl"))!=checksum:
            raise ValueError("dataset split hash mismatch: "+s)
    module,schema=TRAINERS[data["kind"]]
    trainer=importlib.import_module(module)
    dest.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".training-",dir=dest.parent))
    started=timestamp()
    try:
        if progress is not None:
            progress("load_and_verify",0,None)
        kwargs={"epochs":epochs,"batch_size":batch_size,"seed":seed,"threads":threads}
        if progress is not None:
            kwargs["progress"]=progress
        result=trainer.train(payload,stage/"model",**kwargs)
        if progress is not None:
            progress("publish",0,None)
        report=read_json(stage/"model"/"report.json")
        weights_hash=hash_file(stage/"model"/"weights.npz")
        if (result!=report or report.get("schema")!=schema
                or report.get("source_sha256")!=expected
                or report.get("weights_sha256")!=weights_hash):
            raise ValueError("training output identity mismatch")
        if hash_file(path/"dataset.json")!=source_hash:
            raise ValueError("dataset catalog changed during training")
        for s,checksum in expected.items():
            if hash_file(payload/(s+".jsonl"))!=checksum:
                raise ValueError("dataset split changed during training: "+s)
        record={"code_revision":revision if revision and revision==code_revision() else None,
                "schema":RUN_SCHEMA,"id":run,"dataset_id":dataset,"kind":data["kind"],
                "dataset_record_sha256":source_hash,"trainer":module,"trainer_version":__version__,
                "started_at":started,"completed_at":timestamp(),"status":"completed",
                "config":{"epochs":epochs,"batch_size":batch_size,"seed":seed,"threads":threads},
                "source_sha256":expected,"report_sha256":hash_file(stage/"model"/"report.json"),
                "weights_sha256":weights_hash,"model_path":"model","test_evaluated":False,
                "art_approved":False,"promotion_approved":False}
        write_json(stage/"run.json",record)
        publish(stage,dest)
        return record
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def catalog(root):
    result={"datasets":[],"runs":[],"invalid":[]}
    for kind,filename,schema in (("datasets","dataset.json",DATASET_SCHEMA),("runs","run.json",RUN_SCHEMA)):
        parent=Path(root).resolve()/kind
        if parent.is_symlink():
            raise ValueError("catalog parent must not be a symlink")
        if not parent.exists():
            continue
        for p in sorted(parent.iterdir()):
            if p.name.startswith("."):
                continue
            try:
                identifier(p.name)
                if p.is_symlink() or not p.is_dir():
                    raise ValueError("invalid catalog entry")
                record=read_json(p/filename)
                if record.get("schema")!=schema or record.get("id")!=p.name:
                    raise ValueError("invalid catalog identity")
                result[kind].append(record)
            except (ValueError,OSError,KeyError,TypeError) as exc:
                result["invalid"].append({"kind":kind,"id":p.name,"reason":str(exc)})
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True,help="Persistent local data directory")
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("list")
    gen=sub.add_parser("generate")
    gen.add_argument("--id",required=True)
    gen.add_argument("--kind",choices=tuple(PROFILES),required=True)
    gen.add_argument("--profile")
    gen.add_argument("--seed",type=int,default=729)
    gen.add_argument("--size",type=int,default=96)
    for key in ("count","train-count","validation-count","test-count"):
        gen.add_argument("--"+key,type=int)
    gen.add_argument("--recipes-only",action="store_true")
    gen.add_argument("--materials",action="store_true")
    tr=sub.add_parser("train")
    tr.add_argument("--dataset",required=True)
    tr.add_argument("--run",required=True)
    tr.add_argument("--epochs",type=int,default=25)
    tr.add_argument("--batch-size",type=int,default=64)
    tr.add_argument("--seed",type=int,default=729)
    tr.add_argument("--threads",type=int)
    a=p.parse_args()
    try:
        if a.command=="list":
            result=catalog(a.root)
        elif a.command=="generate":
            result=generate_dataset(a.root,a.id,a.kind,a.profile,a.seed,a.size,
                                    a.count,a.train_count,a.validation_count,a.test_count,
                                    a.recipes_only,a.materials)
        else:
            result=train_dataset(a.root,a.dataset,a.run,a.epochs,a.batch_size,a.seed,a.threads)
        print(json.dumps(result,ensure_ascii=False,allow_nan=False))
    except (ValueError,OSError,KeyError,TypeError,ImportError) as exc:
        p.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
