"""Experimental regression of local skeleton frames, CPU only."""
import argparse
import json
import math
from collections import Counter
from pathlib import Path
import shutil
import tempfile
import time
import numpy as np
import torch
from torch import nn
from a7_dataset.anatomy import PARENTS
from a7_dataset.anatomy_rig import extract_rig
from a7_dataset.anatomy_rig_export import verified_rows
from a7_dataset.anatomy_vector import (FIELDS,INPUT_WIDTH,OUTPUT_WIDTH,contract,
                                       features,normalize,reconstruct,active_mask,compare_rigs)
from a7_dataset.audit import read_small
from a7_dataset.batch import digest,json_bytes

SCHEMA="A7_ANATOMY_MLP_V1"
HIDDEN=128

def build_model():
    return nn.Sequential(nn.Linear(INPUT_WIDTH,HIDDEN),nn.GELU(),
                         nn.Linear(HIDDEN,HIDDEN),nn.GELU(),
                         nn.Linear(HIDDEN,OUTPUT_WIDTH),nn.Tanh())

def load_split(batch,split):
    rows=[]
    for row in verified_rows(batch,split):
        attrs=row["input"]["attributes"]
        rig=extract_rig(row["target"]["recipe"])
        vector=normalize(rig)
        reconstruct(attrs,vector)
        rows.append((row["sample_id"],attrs,rig,vector))
    if not rows:
        raise ValueError("empty anatomy split")
    return rows

def loss_function(pred,target):
    delta=(pred-target).reshape(-1,len(PARENTS),len(FIELDS))
    circular=torch.as_tensor([f=="rotation" for f in FIELDS],device=pred.device)
    mask=torch.from_numpy(active_mask()).to(pred.device)
    error=torch.where(circular,1-torch.cos(math.pi*delta),delta.square())
    return error[:,mask].mean()

def predict(model,attrs):
    with torch.no_grad():
        result=model(torch.from_numpy(features(attrs)).unsqueeze(0))[0].cpu().numpy()
    result=result.reshape(len(PARENTS),len(FIELDS))
    return reconstruct(attrs,np.where(active_mask(),result,0.))

def evaluate(rows,predictor):
    sums=Counter()
    failures=Counter()
    previews=[]
    valid=0
    for sample_id,attrs,target,_ in rows:
        try:
            rig=predictor(attrs)
            metrics=compare_rigs(rig,target)
        except (ValueError,TypeError,KeyError,IndexError,FloatingPointError) as exc:
            failures[str(exc)]+=1
            continue
        sums.update(metrics)
        valid+=1
        if len(previews)<6:
            previews.append({"sample_id":sample_id,"rig":rig,"metrics":metrics})
    names=("joint_error_px","center_error_px","angle_error_deg","radii_mae_px","bone_length_error_px")
    return {"total":len(rows),"valid":valid,"rejected":len(rows)-valid,
            "coverage":valid/len(rows),"errors_valid_only":{k:sums[k]/valid if valid else None for k in names},
            "failure_reasons":dict(failures)},previews

def train(batch,output,epochs=25,batch_size=64,seed=729,threads=None,progress=None):
    if epochs<1 or batch_size<1 or (threads is not None and threads<1) or not 0<=seed<2**32:
        raise ValueError("invalid pilot configuration")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    meta=json.loads(read_small(Path(batch)/"batch.json"))
    training=load_split(batch,"train")
    validation=load_split(batch,"validation")
    if {r[0] for r in training}&{r[0] for r in validation}:
        raise ValueError("sample leakage")
    categories={r[1]["category"] for r in training}
    val_categories={r[1]["category"] for r in validation}
    if categories&val_categories:
        raise ValueError("proportion family leakage")
    if threads is not None:
        torch.set_num_threads(threads)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    model=build_model()
    opt=torch.optim.AdamW(model.parameters(),lr=.001)
    x=torch.from_numpy(np.stack([features(r[1]) for r in training]))
    y=torch.tensor(np.stack([r[3].reshape(-1) for r in training]),dtype=torch.float32)
    gen=torch.Generator().manual_seed(seed)
    history=[]
    start=time.perf_counter()
    for _ in range(epochs):
        model.train()
        total=0.
        for ix in torch.randperm(len(x),generator=gen).split(batch_size):
            opt.zero_grad(set_to_none=True)
            loss=loss_function(model(x[ix]),y[ix])
            if not torch.isfinite(loss):
                raise ValueError("nonfinite loss")
            loss.backward()
            opt.step()
            total+=float(loss.detach())*len(ix)
        history.append(total/len(x))
        if progress is not None:
            progress("training",len(history),epochs)
    seconds=time.perf_counter()-start
    if progress is not None:
        progress("validation",0,None)
    model.eval()
    neural,examples=evaluate(validation,lambda a:predict(model,a))
    # Baseline transfers a training rig from the nearest nominal condition.
    # No target or validation statistics used. Tie-break by sample identity.
    reference_vectors=[(r[0],features(r[1]),r[3]) for r in training]
    def nearest(attrs):
        f=features(attrs)
        chosen=min(reference_vectors,key=lambda r:(float(np.sum((r[1]-f)**2)),r[0]))
        return reconstruct(attrs,chosen[2])
    baseline,_=evaluate(validation,nearest)
    # A stronger deterministic average baseline for the nearest condition;
    # circular mean for rotations, ordinary mean for the other parameters.
    def mean_nearest(attrs):
        f=features(attrs)
        distances=[float(np.sum((v-f)**2)) for _,v,_ in reference_vectors]
        values=np.stack([r[2] for r,d in zip(reference_vectors,distances) if d==min(distances)])
        mean=values.mean(axis=0)
        angle=values[:,:,4]*math.pi
        mean[:,4]=np.arctan2(np.sin(angle).mean(axis=0),np.cos(angle).mean(axis=0))/math.pi
        return reconstruct(attrs,mean)
    average,_=evaluate(validation,mean_nearest)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-anatomy-pilot-",dir=output.parent))
    try:
        np.savez_compressed(stage/"weights.npz",**{k:v.detach().cpu().numpy() for k,v in model.state_dict().items()})
        for i,example in enumerate(examples):
            (stage/f"rig-{i:02d}.json").write_bytes(json_bytes(example)+b"\n")
        report={"schema":SCHEMA,"vector_contract":contract(),"hidden":[HIDDEN,HIDDEN],
                "evaluation":"held_out_proportion_families",
                "config":{"epochs":epochs,"batch_size":batch_size,"seed":seed,"threads":torch.get_num_threads(),"device":"cpu"},
                "torch":str(torch.__version__),"source_sha256":{s:meta["splits"][s]["sha256"] for s in ("train","validation")},
                "train_samples":len(training),"validation_samples":len(validation),
                "train_families":sorted(categories),"validation_families":sorted(val_categories),
                "training_loss":history,"training_seconds":seconds,"neural":neural,
                "nearest_baseline":baseline,"mean_nearest_baseline":average,"predictions":examples,
                "weights_sha256":digest((stage/"weights.npz").read_bytes()),
                "test_evaluated":False,"raster_evaluated":False,"art_approved":False,"promotion_approved":False}
        (stage/"report.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    parser=argparse.ArgumentParser(description="Experimental anatomy rig training")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--epochs",type=int,default=25)
    parser.add_argument("--batch-size",type=int,default=64)
    parser.add_argument("--seed",type=int,default=729)
    parser.add_argument("--threads",type=int,default=None)
    a=parser.parse_args()
    try:
        print(json.dumps(train(a.batch,a.output,a.epochs,a.batch_size,a.seed,a.threads),allow_nan=False))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
