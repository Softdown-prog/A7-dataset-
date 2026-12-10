"""Local CPU object inference using the exact published MLP V1 architecture."""
import argparse
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile, BadZipFile
import numpy as np
from .audit import read_small
from .baseline import corpus_rows
from .batch import digest,json_bytes
from .commands import encode
from .inference import gelu
from .object_vector import (contract,features,reconstruct_object,MAX_PARTS,FIELDS,HEADS,
                            validate_attrs)
from .object_model_contract import (MODEL_SCHEMA,HIDDEN,POLICIES,weight_shapes,
                                    support_key,decode_heads)
from .render import render

RESULT_SCHEMA="A7_OBJECT_INFERENCE_V1"

class ObjectModel:
    def __init__(self,run,training_corpus=None):
        root=Path(run)
        raw_report=read_small(root/"report.json")
        report=json.loads(raw_report)
        if (report.get("schema")!=MODEL_SCHEMA or report.get("contract")!=contract()
                or report.get("hidden")!=HIDDEN or report.get("evaluation")!="seed_group_in_domain"):
            raise ValueError("incompatible object model contract")
        self.report_sha256=digest(raw_report)
        self.weights_sha256=report.get("weights_sha256")
        raw=read_small(root/"weights.npz")
        if digest(raw)!=self.weights_sha256:
            raise ValueError("weights hash mismatch")
        shapes=weight_shapes()
        try:
            with ZipFile(BytesIO(raw)) as archive:
                entries=archive.infolist()
                if len(entries)!=len(shapes) or {e.filename for e in entries}!={k+".npy" for k in shapes}:
                    raise ValueError("unexpected weight archive members")
                for entry in entries:
                    size=math.prod(shapes[entry.filename[:-4]])*4
                    if not size<=entry.file_size<=size+1024:
                        raise ValueError("unexpected weight archive size")
            with np.load(BytesIO(raw),allow_pickle=False) as arrays:
                self.weights={}
                for k,shape in shapes.items():
                    a=arrays[k]
                    if a.shape!=shape or a.dtype!=np.dtype("float32") or not np.isfinite(a).all():
                        raise ValueError("invalid weight array: "+k)
                    a.setflags(write=False)
                    self.weights[k]=a
        except (BadZipFile,EOFError) as exc:
            raise ValueError("invalid weights archive") from exc
        support=report.get("training_support")
        self.legacy_support=support is None
        if support is None:
            if training_corpus is None:
                raise ValueError("legacy object model requires original training corpus")
            meta=json.loads(read_small(Path(training_corpus)/"corpus.json"))
            if (meta["evaluation"]!=report["evaluation"] or
                meta["splits"]["train"]["sha256"]!=report["source_sha256"]["train"]):
                raise ValueError("training corpus hash mismatch")
            rows=[r for r in corpus_rows(training_corpus,"train")
                  if r["target"]["recipe"].get("version")==2 and "parts" in r["target"]["recipe"]]
            if len(rows)!=report["train_samples"]:
                raise ValueError("training corpus count mismatch")
            self.support={support_key(r["input"]["attributes"]) for r in rows}
        else:
            if not isinstance(support,list):
                raise ValueError("invalid training support")
            self.support=set()
            for attrs in support:
                self.support.add(support_key(attrs))
        if not self.support:
            raise ValueError("empty training support")

    def forward(self,attrs):
        def linear(name,x):
            return self.weights[name+".weight"]@x+self.weights[name+".bias"]
        with np.errstate(over="raise",invalid="raise"):
            h=gelu(linear("body.0",features(attrs)))
            h=gelu(linear("body.2",h))
            return {"count":linear("count",h),"light":np.tanh(linear("light",h)),
                    "values":np.tanh(linear("values",h)).reshape(MAX_PARTS,len(FIELDS)),
                    "contacts":np.tanh(linear("contacts",h)).reshape(MAX_PARTS,2),
                    **{k:linear("categorical."+k,h).reshape(MAX_PARTS,n) for k,n in HEADS.items()}}

    def predict(self,attrs,policy="raw"):
        validate_attrs(attrs)
        if policy not in POLICIES:
            raise ValueError("unknown graph decoding policy")
        result={"schema":RESULT_SCHEMA,"input":attrs,"policy":policy,
                "model":{"schema":MODEL_SCHEMA,"weights_sha256":self.weights_sha256,
                         "report_sha256":self.report_sha256,"legacy_support_from_corpus":self.legacy_support},
                "art_approved":False,"promotion_approved":False}
        if support_key(attrs) not in self.support:
            return {**result,"status":"rejected","reason":"unsupported_training_condition"}
        try:
            graph,changes=decode_heads(attrs,self.forward(attrs),policy)
            result.update(prediction=graph,categorical_choices_changed=changes)
            recipe=reconstruct_object(attrs,graph)
        except (ValueError,FloatingPointError) as exc:
            return {**result,"status":"rejected","reason":str(exc)}
        return {**result,"status":"candidate","recipe":recipe,"commands":encode(recipe)}

def export_prediction(run,attrs,output,policy="raw",training_corpus=None):
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    result=ObjectModel(run,training_corpus).predict(attrs,policy)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-object-inference-",dir=output.parent))
    try:
        if result["status"]=="candidate":
            png,_=render(result["recipe"])
            (stage/"prediction.png").write_bytes(png)
            result["image_sha256"]=digest(png)
            for key in ("recipe","commands"):
                (stage/(key+".json")).write_bytes(json_bytes(result[key])+b"\n")
        (stage/"result.json").write_bytes(json_bytes(result)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return result
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    parser=argparse.ArgumentParser(description="Experimental CPU object inference")
    parser.add_argument("--model-run",required=True)
    parser.add_argument("--attributes",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--policy",choices=POLICIES,default="raw")
    parser.add_argument("--training-corpus")
    args=parser.parse_args()
    try:
        result=export_prediction(args.model_run,json.loads(read_small(Path(args.attributes))),
                                 args.output,args.policy,args.training_corpus)
        print(json.dumps(result))
        return 0 if result["status"]=="candidate" else 3
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    raise SystemExit(main())
