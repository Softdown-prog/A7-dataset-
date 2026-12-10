"""Portable NumPy inference for the published anatomy MLP; no corpus access."""
import argparse
from io import BytesIO
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
from zipfile import ZipFile,BadZipFile

import numpy as np

from .audit import read_small
from .batch import digest,json_bytes
from .anatomy import FAMILIES
from .anatomy_vector import (contract,features,active_mask,reconstruct,
                             INPUT_WIDTH,OUTPUT_WIDTH,ROLES,FIELDS)
from .inference import gelu

MODEL_SCHEMA="A7_ANATOMY_MLP_V1"
RESULT_SCHEMA="A7_ANATOMY_INFERENCE_V1"
PROTOCOL="held_out_proportion_families"
HIDDEN=128
SHAPES={"0.weight":(HIDDEN,INPUT_WIDTH),"0.bias":(HIDDEN,),
        "2.weight":(HIDDEN,HIDDEN),"2.bias":(HIDDEN,),
        "4.weight":(OUTPUT_WIDTH,HIDDEN),"4.bias":(OUTPUT_WIDTH,)}

def check_sha(value):
    if not isinstance(value,str) or not re.fullmatch("[0-9a-f]{64}",value):
        raise ValueError("expected exact SHA-256")
    return value

def strict_json(raw):
    def pairs(items):
        out={}
        for key,value in items:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key]=value
        return out
    def reject(value):
        raise ValueError("nonfinite JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject)

def validate_report(report,weights_sha):
    if (not isinstance(report,dict) or report.get("schema")!=MODEL_SCHEMA
            or report.get("evaluation")!=PROTOCOL
            or report.get("vector_contract")!=contract()
            or report.get("hidden")!=[HIDDEN,HIDDEN]
            or report.get("weights_sha256")!=weights_sha
            or any(report.get(k) is not False for k in
                   ("test_evaluated","raster_evaluated","art_approved","promotion_approved"))):
        raise ValueError("incompatible experimental anatomy report")
    for key,split in (("train_families","train"),("validation_families","validation")):
        values=report.get(key)
        if (not isinstance(values,list) or not values
                or any(not isinstance(v,str) or FAMILIES.get(v)!=split for v in values)
                or len(values)!=len(set(values))):
            raise ValueError("invalid anatomy family separation")
    sources=report.get("source_sha256")
    if not isinstance(sources,dict) or set(sources)!={"train","validation"}:
        raise ValueError("expected train and validation identities only")
    for v in sources.values():
        check_sha(v)
    if sources["train"]==sources["validation"]:
        raise ValueError("identical train and validation identities")

class AnatomyModel:
    def __init__(self,run,report_sha,weights_sha):
        self.report_sha256=check_sha(report_sha)
        self.weights_sha256=check_sha(weights_sha)
        root=Path(run).resolve(strict=True)
        def snapshot(name,expected):
            path=root/name
            if path.is_symlink() or not path.is_file():
                raise ValueError("invalid model artifact")
            raw=read_small(path)
            if digest(raw)!=expected:
                raise ValueError("model artifact hash mismatch: "+name)
            return raw
        report=strict_json(snapshot("report.json",report_sha))
        validate_report(report,weights_sha)
        raw=snapshot("weights.npz",weights_sha)
        try:
            with ZipFile(BytesIO(raw)) as archive:
                entries=archive.infolist()
                if len(entries)!=len(SHAPES) or {e.filename for e in entries}!={k+".npy" for k in SHAPES}:
                    raise ValueError("unexpected anatomy archive members")
                for e in entries:
                    n=math.prod(SHAPES[e.filename[:-4]])*4
                    if not n<=e.file_size<=n+1024:
                        raise ValueError("unexpected anatomy archive size")
            with np.load(BytesIO(raw),allow_pickle=False) as arrays:
                self.weights={}
                for k,shape in SHAPES.items():
                    a=arrays[k]
                    if a.shape!=shape or a.dtype!=np.dtype("float32") or not np.isfinite(a).all():
                        raise ValueError("invalid anatomy weight tensor: "+k)
                    a.setflags(write=False)
                    self.weights[k]=a
        except (BadZipFile,EOFError) as exc:
            raise ValueError("invalid anatomy archive") from exc
        self.train_families=tuple(report["train_families"])
        self.validation_families=tuple(report["validation_families"])
        self.sources=dict(report["source_sha256"])

    def forward(self,attrs):
        x=features(attrs)
        with np.errstate(over="raise",invalid="raise"):
            for layer in ("0","2","4"):
                x=self.weights[layer+".weight"]@x+self.weights[layer+".bias"]
                if not np.isfinite(x).all():
                    raise ValueError("nonfinite anatomy prediction")
                x=gelu(x) if layer!="4" else np.tanh(x)
            if not np.isfinite(x).all():
                raise ValueError("nonfinite anatomy prediction")
            return np.where(active_mask(),x.reshape(len(ROLES),len(FIELDS)),np.float32(0))

    def predict(self,attrs,allow_extrapolation=False):
        features(attrs)
        if type(allow_extrapolation) is not bool:
            raise ValueError("explicit extrapolation policy required")
        category=attrs["category"]
        domain=("training_family" if category in self.train_families else
                "held_out_validation_family" if category in self.validation_families else
                "held_out_test_family" if FAMILIES[category]=="test" else "unseen_family")
        result={"schema":RESULT_SCHEMA,"input":attrs,"status":"rejected","reason":None,
                "values":None,"rig":None,"family_domain":domain,"extrapolation_allowed":allow_extrapolation,
                "model":{"schema":MODEL_SCHEMA,"report_sha256":self.report_sha256,
                         "weights_sha256":self.weights_sha256,"evaluation":PROTOCOL,
                         "train_families":list(self.train_families),
                         "validation_families":list(self.validation_families),
                         "source_sha256":dict(self.sources)},
                "test_evaluated":False,"raster_evaluated":False,"training_eligible":False,
                "art_approved":False,"promotion_approved":False}
        if domain!="training_family" and not allow_extrapolation:
            result["reason"]="family_not_seen_in_training"
            return result
        try:
            values=self.forward(attrs)
            result["values"]=values.tolist()
            result["rig"]=reconstruct(attrs,values)
            result["status"]="predicted"
        except (ValueError,FloatingPointError) as exc:
            result["reason"]=str(exc)
        return result

def export_prediction(run,attrs,output,report_sha,weights_sha,allow_extrapolation=False):
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    result=AnatomyModel(run,report_sha,weights_sha).predict(attrs,allow_extrapolation)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-anatomy-inference-",dir=output.parent))
    try:
        if result["status"]=="predicted":
            rig=result["rig"]
            result["rig_sha256"]=digest(json_bytes(rig))
            (stage/"rig.json").write_bytes(json_bytes(rig)+b"\n")
        (stage/"result.json").write_bytes(json_bytes(result)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return result
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("model-run","attributes","output","report-sha","weights-sha"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--allow-extrapolation",action="store_true")
    a=p.parse_args()
    try:
        attrs=strict_json(read_small(Path(a.attributes)))
        r=export_prediction(a.model_run,attrs,a.output,a.report_sha,a.weights_sha,a.allow_extrapolation)
        print(json.dumps(r,allow_nan=False))
        return 0 if r["status"]=="predicted" else 3
    except (ValueError,OSError,KeyError,TypeError,OverflowError) as exc:
        p.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    raise SystemExit(main())
