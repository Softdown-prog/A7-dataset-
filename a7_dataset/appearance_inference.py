"""Read-only appearance MLP inference; explicit rig and model identities."""
import argparse
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile,BadZipFile

import numpy as np

from .audit import read_small
from .batch import digest,json_bytes
from .anatomy import FAMILIES
from .anatomy_rig import forward_kinematics
from .anatomy_inference import check_sha,strict_json
from .appearance_vector import (INPUT_WIDTH,OUTPUT_WIDTH,CATEGORICAL_WIDTH,
                                ROLES,MATERIALS,ITEMS,contract,features,reconstruct)
from .inference import gelu

MODEL_SCHEMA="A7_APPEARANCE_MLP_V1"
RESULT_SCHEMA="A7_APPEARANCE_INFERENCE_V1"
PROTOCOL="held_out_proportion_families"
HIDDEN=128
SHAPES={}
for name,width,inputs in (("body.0",HIDDEN,INPUT_WIDTH),("body.2",HIDDEN,HIDDEN),
                          ("values",OUTPUT_WIDTH,HIDDEN),("categories",CATEGORICAL_WIDTH,HIDDEN)):
    SHAPES[name+".weight"]=(width,inputs)
    SHAPES[name+".bias"]=(width,)

def validate_report(report,weights_sha):
    if (not isinstance(report,dict) or report.get("schema")!=MODEL_SCHEMA
            or report.get("evaluation")!=PROTOCOL or report.get("contract")!=contract()
            or report.get("hidden")!=[HIDDEN,HIDDEN]
            or report.get("parameters")!=sum(math.prod(s) for s in SHAPES.values())
            or report.get("weights_sha256")!=weights_sha
            or any(report.get(k) is not False for k in ("test_evaluated","art_approved","promotion_approved"))):
        raise ValueError("incompatible experimental appearance report")
    for key,split in (("train_families","train"),("validation_families","validation")):
        v=report.get(key)
        if (not isinstance(v,list) or not v or any(not isinstance(x,str) or FAMILIES.get(x)!=split for x in v)
                or len(set(v))!=len(v)):
            raise ValueError("invalid appearance family separation")
    sources=report.get("source_sha256")
    if not isinstance(sources,dict) or set(sources)!={"train","validation"}:
        raise ValueError("expected train and validation identities only")
    for v in sources.values():
        check_sha(v)
    if sources["train"]==sources["validation"]:
        raise ValueError("identical train and validation identities")

class AppearanceModel:
    def __init__(self,run,report_sha,weights_sha):
        self.report_sha256=check_sha(report_sha)
        self.weights_sha256=check_sha(weights_sha)
        root=Path(run).resolve(strict=True)
        def snapshot(name,expected):
            p=root/name
            if p.is_symlink() or not p.is_file():
                raise ValueError("invalid model artifact")
            raw=read_small(p)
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
                    raise ValueError("unexpected appearance archive members")
                for e in entries:
                    n=math.prod(SHAPES[e.filename[:-4]])*4
                    if not n<=e.file_size<=n+1024:
                        raise ValueError("unexpected appearance archive size")
            with np.load(BytesIO(raw),allow_pickle=False) as arrays:
                self.weights={}
                for k,shape in SHAPES.items():
                    a=arrays[k]
                    if a.shape!=shape or a.dtype!=np.dtype("float32") or not np.isfinite(a).all():
                        raise ValueError("invalid appearance tensor: "+k)
                    a.setflags(write=False)
                    self.weights[k]=a
        except (BadZipFile,EOFError) as exc:
            raise ValueError("invalid appearance archive") from exc
        self.train_families=tuple(report["train_families"])
        self.validation_families=tuple(report["validation_families"])
        self.sources=dict(report["source_sha256"])

    def forward(self,attrs):
        x=features(attrs)
        with np.errstate(over="raise",invalid="raise"):
            def linear(name,vector):
                y=self.weights[name+".weight"]@vector+self.weights[name+".bias"]
                if not np.isfinite(y).all():
                    raise ValueError("nonfinite appearance prediction")
                return y
            for name in ("body.0","body.2"):
                x=gelu(linear(name,x))
            return np.tanh(linear("values",x)),linear("categories",x)

    def predict(self,attrs,rig,allow_extrapolation=False):
        features(attrs)
        forward_kinematics(rig)
        if rig["condition"]!={k:v for k,v in attrs.items() if k!="style"}:
            raise ValueError("rig condition mismatch")
        if type(allow_extrapolation) is not bool:
            raise ValueError("explicit extrapolation policy required")
        family=attrs["category"]
        domain=("training_family" if family in self.train_families else
                "held_out_validation_family" if family in self.validation_families else
                "held_out_test_family" if FAMILIES[family]=="test" else "unseen_family")
        result={"schema":RESULT_SCHEMA,"input":attrs,"rig_sha256":digest(json_bytes(rig)),
                "status":"rejected","reason":None,"values":None,"categories":None,"outfit":None,
                "family_domain":domain,"extrapolation_allowed":allow_extrapolation,
                "model":{"schema":MODEL_SCHEMA,"report_sha256":self.report_sha256,"weights_sha256":self.weights_sha256,
                         "evaluation":PROTOCOL,"source_sha256":dict(self.sources)},
                "test_evaluated":False,"raster_evaluated":False,"training_eligible":False,
                "art_approved":False,"promotion_approved":False}
        if domain!="training_family" and not allow_extrapolation:
            result["reason"]="family_not_seen_in_training"
            return result
        try:
            v,l=self.forward(attrs)
            n=len(ROLES)*len(MATERIALS)
            c=np.asarray([*l[:n].reshape(len(ROLES),len(MATERIALS)).argmax(1),l[n:].argmax()],dtype=np.int64)
            if not c[-1]:
                v[-9:]=0.
            result.update(values=v.tolist(),categories=c.tolist())
            result["outfit"]=reconstruct(rig,v,c)
            result["status"]="predicted"
        except (ValueError,FloatingPointError) as exc:
            result["reason"]=str(exc)
        return result

def export_prediction(run,attrs,rig,output,report_sha,weights_sha,allow_extrapolation=False):
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    result=AppearanceModel(run,report_sha,weights_sha).predict(attrs,rig,allow_extrapolation)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-appearance-inference-",dir=output.parent))
    try:
        if result["status"]=="predicted":
            result["outfit_sha256"]=digest(json_bytes(result["outfit"]))
            (stage/"outfit.json").write_bytes(json_bytes(result["outfit"])+b"\n")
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
    for k in ("model-run","attributes","rig","output","report-sha","weights-sha"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--allow-extrapolation",action="store_true")
    a=p.parse_args()
    try:
        r=export_prediction(a.model_run,strict_json(read_small(Path(a.attributes))),
                            strict_json(read_small(Path(a.rig))),a.output,a.report_sha,a.weights_sha,a.allow_extrapolation)
        print(json.dumps(r,allow_nan=False))
        return 0 if r["status"]=="predicted" else 3
    except (ValueError,OSError,KeyError,TypeError,OverflowError) as exc:
        p.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    raise SystemExit(main())
