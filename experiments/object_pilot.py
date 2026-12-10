"""Optional multi-head object graph regression; independent of primitive weights."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import shutil
import tempfile
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from a7_dataset.audit import read_small
from a7_dataset.baseline import corpus_rows, RetrievalBaseline, compare_render
from a7_dataset.batch import digest,json_bytes
from a7_dataset.commands import decode
from a7_dataset.object_vector import (SCHEMA, MAX_PARTS, FIELDS, HEADS, INPUT_WIDTH,
                                      contract,features,normalize_object,reconstruct_object)
from a7_dataset.render import render
from a7_dataset.supervised import condition

from a7_dataset.object_model_contract import MODEL_SCHEMA,HIDDEN,decode_heads,support_key
from a7_dataset.object_metrics import compare_structure

class ObjectModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.body=nn.Sequential(nn.Linear(INPUT_WIDTH,HIDDEN),nn.GELU(),
                                nn.Linear(HIDDEN,HIDDEN),nn.GELU())
        self.count=nn.Linear(HIDDEN,MAX_PARTS-1)
        self.light=nn.Linear(HIDDEN,2)
        self.categorical=nn.ModuleDict({k:nn.Linear(HIDDEN,MAX_PARTS*n) for k,n in HEADS.items()})
        self.values=nn.Linear(HIDDEN,MAX_PARTS*len(FIELDS))
        self.contacts=nn.Linear(HIDDEN,MAX_PARTS*2)

    def forward(self,x):
        h=self.body(x)
        return {"count":self.count(h),"light":self.light(h).tanh(),
                "values":self.values(h).reshape(-1,MAX_PARTS,len(FIELDS)).tanh(),
                "contacts":self.contacts(h).reshape(-1,MAX_PARTS,2).tanh(),
                **{k:self.categorical[k](h).reshape(-1,MAX_PARTS,n) for k,n in HEADS.items()}}

def load_rows(root,split):
    result=[]
    skipped=0
    for row in corpus_rows(root,split):
        recipe=row["target"]["recipe"]
        if recipe.get("version")!=2 or "parts" not in recipe:
            skipped+=1
            continue
        target=normalize_object(recipe)
        reconstruct_object(row["input"]["attributes"],target)
        result.append(row)
    if not result:
        raise ValueError("no V2 compositions")
    return result,skipped

def tensors(rows):
    n=len(rows)
    x=np.stack([features(r["input"]["attributes"]) for r in rows])
    data={"count":torch.zeros(n,dtype=torch.long),"light":torch.zeros(n,2),
          "values":torch.zeros(n,MAX_PARTS,len(FIELDS)),
          "contacts":torch.zeros(n,MAX_PARTS,2),"mask":torch.zeros(n,MAX_PARTS,dtype=torch.bool),
          **{k:torch.zeros(n,MAX_PARTS,dtype=torch.long) for k in HEADS}}
    for i,row in enumerate(rows):
        target=normalize_object(row["target"]["recipe"])
        data["count"][i]=len(target["parts"])-2
        data["light"][i]=torch.tensor(target["light"])
        for j,part in enumerate(target["parts"]):
            data["mask"][i,j]=True
            for k in HEADS:
                data[k][i,j]=part[k]
            data["values"][i,j]=torch.tensor(part["values"])
            data["contacts"][i,j]=torch.tensor(part["contact"])
    return torch.from_numpy(x),data

def loss_function(pred,target):
    mask=target["mask"]
    loss=F.cross_entropy(pred["count"],target["count"])
    light_delta=pred["light"]-target["light"]
    loss=loss+(1-torch.cos(math.pi*light_delta[:,0])).mean()+light_delta[:,1].square().mean()
    for k in HEADS:
        loss=loss+F.cross_entropy(pred[k][mask],target[k][mask])
    delta=pred["values"][mask]-target["values"][mask]
    circular=torch.tensor([f in ("angle","phase") for f in FIELDS],device=delta.device)
    loss=loss+torch.where(circular,1-torch.cos(math.pi*delta),delta.square()).mean()
    child=mask.clone()
    child[:,0]=False
    loss=loss+F.mse_loss(pred["contacts"][child],target["contacts"][child])
    return loss

def predict(model,attrs,policy="raw"):
    with torch.no_grad():
        heads={k:v[0].cpu().numpy() for k,v in model(torch.from_numpy(features(attrs)).unsqueeze(0)).items()}
    graph,_=decode_heads(attrs,heads,policy)
    return reconstruct_object(attrs,graph)

def evaluate(rows,predictor):
    failures=Counter()
    total=len(rows)
    valid=matched=0
    iou=f1=mae=0.
    previews=[]
    structural=Counter()
    distance_sum=0.
    contact_count=0
    for row in rows:
        attrs=row["input"]["attributes"]
        try:
            recipe=predictor(attrs)
            if recipe is None:
                raise ValueError("no candidate")
            metrics=compare_render(recipe,row["target"]["recipe"])
            structure=compare_structure(recipe,row["target"]["recipe"])
        except (ValueError,TypeError,KeyError,IndexError) as exc:
            failures[str(exc)]+=1
            continue
        valid+=1
        matched+=condition(recipe)["attributes"]==attrs
        j=metrics["mask_iou"]
        iou+=j
        f1+=2*j/(1+j)
        mae+=metrics["rgba_mae"]
        contact_count+=structure["contact_edges_matched"]
        distance_sum+=(structure["contact_distance_px_matched"] or 0.)*structure["contact_edges_matched"]
        structural.update({k:v for k,v in structure.items() if k not in ("contact_edges_matched","contact_distance_px_matched")})
        if len(previews)<6:
            previews.append((row["sample_id"],recipe))
    return {"total":total,"rendered":valid,"rejected":total-valid,"coverage":valid/total,
            "condition_match_rate_all":matched/total,"mask_iou_all_invalid_zero":iou/total,
            "mask_f1_all_invalid_zero":f1/total,"rgba_mae_rendered":mae/valid if valid else None,
            "structure_all_invalid_zero":{k:structural[k]/total for k in ("part_count_exact","role_f1","edge_f1","visible_part_iou","shape_match_all_roles","material_match_all_roles","contact_edge_coverage")},
            "contact_edges_matched":contact_count,
            "contact_distance_px_matched":distance_sum/contact_count if contact_count else None,
            "failure_reasons":dict(failures)},previews

def train(corpus,output,epochs=25,batch_size=64,seed=729,threads=None,progress=None):
    if epochs<1 or batch_size<1 or (threads is not None and threads<1) or not 0<=seed<2**32:
        raise ValueError("invalid training configuration")
    root,output=Path(corpus),Path(output)
    if output.exists():
        raise FileExistsError(output)
    meta=json.loads(read_small(root/"corpus.json"))
    if meta["evaluation"]!="seed_group_in_domain":
        raise ValueError("in-domain corpus required")
    train_rows,skipped_train=load_rows(root,"train")
    val_rows,skipped_val=load_rows(root,"validation")
    if {r["sample_id"] for r in train_rows}&{r["sample_id"] for r in val_rows}:
        raise ValueError("sample leakage")
    def groups(rows):
        return {(r["input"]["attributes"]["category"],r["input"]["attributes"]["variant"]) for r in rows}
    if groups(train_rows)!=groups(val_rows):
        raise ValueError("category/variant mismatch")
    if threads is not None:
        torch.set_num_threads(threads)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    model=ObjectModel()
    optimizer=torch.optim.AdamW(model.parameters(),lr=.001)
    x,target=tensors(train_rows)
    generator=torch.Generator().manual_seed(seed)
    history=[]
    start=time.perf_counter()
    for epoch in range(epochs):
        model.train()
        accumulated=0.
        for indices in torch.randperm(len(x),generator=generator).split(batch_size):
            optimizer.zero_grad(set_to_none=True)
            loss=loss_function(model(x[indices]),{k:v[indices] for k,v in target.items()})
            if not torch.isfinite(loss):
                raise ValueError("nonfinite loss")
            loss.backward()
            optimizer.step()
            accumulated+=float(loss.detach())*len(indices)
        history.append(accumulated/len(x))
        if progress is not None:
            progress("training",len(history),epochs)
    train_seconds=time.perf_counter()-start
    if progress is not None:
        progress("validation",0,None)
    model.eval()
    neural,examples=evaluate(val_rows,lambda a:predict(model,a))
    topology,_=evaluate(val_rows,lambda a:predict(model,a,"topology"))
    baseline=RetrievalBaseline(train_rows)
    def retrieve(attrs):
        p=baseline.predict(attrs)
        return decode(p) if p is not None else None
    reference,_=evaluate(val_rows,retrieve)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-object-pilot-",dir=output.parent))
    try:
        np.savez_compressed(stage/"weights.npz",**{k:v.detach().cpu().numpy() for k,v in model.state_dict().items()})
        previews=[]
        for i,(sample_id,recipe) in enumerate(examples):
            png,_=render(recipe)
            name=f"prediction-{i:02d}.png"
            (stage/name).write_bytes(png)
            previews.append({"sample_id":sample_id,"recipe":recipe,"image":name,"image_sha256":digest(png)})
        report={"schema":MODEL_SCHEMA,"contract":contract(),"hidden":HIDDEN,
                "evaluation":meta["evaluation"],"torch":str(torch.__version__),
                "source_sha256":{s:meta["splits"][s]["sha256"] for s in ("train","validation")},
                "config":{"epochs":epochs,"batch_size":batch_size,"seed":seed,"threads":torch.get_num_threads()},
                "train_samples":len(train_rows),"validation_samples":len(val_rows),
                "skipped":{"train":skipped_train,"validation":skipped_val},
                "training_seconds":train_seconds,"training_loss":history,"neural":neural,
                "retrieval_baseline":reference,"predictions":previews,
                "neural_topology":topology,
                "training_support":[next(r["input"]["attributes"] for r in train_rows if support_key(r["input"]["attributes"])==key) for key in sorted({support_key(r["input"]["attributes"]) for r in train_rows})],
                "weights_sha256":digest((stage/"weights.npz").read_bytes()),
                "test_evaluated":False,"art_approved":False,"promotion_approved":False}
        (stage/"report.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    parser=argparse.ArgumentParser(description="Experimental V2 object graph trainer")
    parser.add_argument("--corpus",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--epochs",type=int,default=25)
    parser.add_argument("--batch-size",type=int,default=64)
    parser.add_argument("--seed",type=int,default=729)
    parser.add_argument("--threads",type=int,default=None)
    args=parser.parse_args()
    try:
        print(json.dumps(train(args.corpus,args.output,args.epochs,args.batch_size,args.seed,args.threads)))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
