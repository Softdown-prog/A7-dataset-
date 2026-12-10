"""CPU appearance pilot with separate numeric and categorical outputs."""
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
from a7_dataset.appearance_vector import (INPUT_WIDTH,OUTPUT_WIDTH,CATEGORICAL_WIDTH,
    CIRCULAR,ROLES,MATERIALS,ITEMS,contract,features,normalize,reconstruct)
from a7_dataset.appearance_export import verified_rows
from a7_dataset.character_appearance import render_sample
from a7_dataset.audit import read_small
from a7_dataset.batch import digest,json_bytes
from a7_dataset.maps import encode

SCHEMA="A7_APPEARANCE_MLP_V1"
HIDDEN=128

class AppearanceModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.body=nn.Sequential(nn.Linear(INPUT_WIDTH,HIDDEN),nn.GELU(),
                                nn.Linear(HIDDEN,HIDDEN),nn.GELU())
        self.values=nn.Linear(HIDDEN,OUTPUT_WIDTH)
        self.categories=nn.Linear(HIDDEN,CATEGORICAL_WIDTH)
    def forward(self,x):
        h=self.body(x)
        return self.values(h).tanh(),self.categories(h)

def load(batch,split):
    rows=[]
    for row in verified_rows(batch,split):
        t=row["target"]
        v,c,mask=normalize(t["outfit"],t["rig"])
        rows.append((row,v,c,mask))
    if not rows:
        raise ValueError("empty appearance split")
    return rows

def tensors(rows):
    return (torch.from_numpy(np.stack([features(r[0]["input"]["attributes"]) for r in rows])),
            torch.from_numpy(np.stack([r[1] for r in rows])),
            torch.from_numpy(np.stack([r[2] for r in rows])),
            torch.from_numpy(np.stack([r[3] for r in rows])))

def loss_function(pred,logits,y,c,mask):
    delta=pred-y
    circular=torch.as_tensor(CIRCULAR,device=pred.device)
    errors=torch.where(circular,1-torch.cos(math.pi*delta),delta.square())
    numeric=(errors*mask).sum()/mask.sum().clamp_min(1)
    n=len(ROLES)*len(MATERIALS)
    cat=nn.functional.cross_entropy(logits[:,:n].reshape(-1,len(MATERIALS)),c[:,:-1].reshape(-1))
    item=nn.functional.cross_entropy(logits[:,n:],c[:,-1])
    return numeric+cat+item

def predict(model,attrs):
    with torch.no_grad():
        v,l=model(torch.from_numpy(features(attrs)).unsqueeze(0))
    v,l=v[0].numpy(),l[0].numpy()
    n=len(ROLES)*len(MATERIALS)
    c=np.asarray([*l[:n].reshape(len(ROLES),len(MATERIALS)).argmax(1),l[n:].argmax()],dtype=np.int64)
    if not c[-1]:
        v[-9:]=0.
    return v,c

def mean_baseline(rows):
    groups={}
    for style in sorted({r[0]["input"]["attributes"]["style"] for r in rows}):
        group=[r for r in rows if r[0]["input"]["attributes"]["style"]==style]
        vs=np.stack([r[1] for r in group])
        cs=np.stack([r[2] for r in group])
        masks=np.stack([r[3] for r in group])
        out=np.zeros(OUTPUT_WIDTH,dtype=np.float32)
        for i in range(OUTPUT_WIDTH):
            a=vs[masks[:,i],i]
            if len(a):
                out[i]=np.arctan2(np.sin(a*math.pi).mean(),np.cos(a*math.pi).mean())/math.pi if CIRCULAR[i] else a.mean()
        cats=np.asarray([np.bincount(cs[:,i]).argmax() for i in range(cs.shape[1])],dtype=np.int64)
        if not cats[-1]:
            out[-9:]=0.
        groups[style]=(out,cats)
    return lambda attrs:groups[attrs["style"]]

def evaluate(rows,predictor):
    sums=Counter()
    failures=Counter()
    previews=[]
    valid=0
    material_correct=item_correct=0
    for row,truth,classes,mask in rows:
        attrs=row["input"]["attributes"]
        target=row["target"]
        try:
            v,c=predictor(attrs)
            outfit=reconstruct(target["rig"],v,c)
            material_correct+=int((c[:-1]==classes[:-1]).sum())
            item_correct+=int(c[-1]==classes[-1])
            image,_,_,equipment,_=render_sample(target["body"],target["rig"],target["appearance"],outfit)
            ref,_,_,ref_eq,_=render_sample(target["body"],target["rig"],target["appearance"],target["outfit"])
        except (ValueError,FloatingPointError,KeyError,TypeError) as exc:
            failures[str(exc)]+=1
            continue
        # Missing predicted equipment is not a valid numeric comparison.
        active=mask.copy()
        if not c[-1] or c[-1]!=classes[-1]:
            active[-9:]=False
        delta=np.abs(v-truth)
        delta=np.where(CIRCULAR,np.minimum(delta,2-delta),delta)
        union=(image[:,:,3]>0)|(ref[:,:,3]>0)
        intersection=(image[:,:,3]>0)&(ref[:,:,3]>0)
        eq_union=equipment|ref_eq
        sums.update({"numeric_mae_valid_shared":float(delta[active].mean()),
                     "wardrobe_rgb_mae":float(np.mean([np.mean(np.abs(np.asarray(outfit["wardrobe"][role]["color"])-target["outfit"]["wardrobe"][role]["color"])) for role in ROLES])),
                     "rgba_mae_union":float(np.abs(image.astype(float)-ref.astype(float))[union].mean()),
                     "silhouette_iou":float(intersection.sum()/union.sum()),
                     "equipment_iou":float((equipment&ref_eq).sum()/eq_union.sum()) if eq_union.any() else 1.})
        valid+=1
        if len(previews)<6:
            previews.append((row["sample_id"],outfit,image))
    n=len(rows)
    return {"samples":n,"valid":valid,"rejected":n-valid,"reasons":dict(failures),
            "coverage":valid/n,"material_accuracy_all":material_correct/(n*len(ROLES)),
            "item_accuracy_all":item_correct/n,
            "metrics_valid_only":{k:v/valid for k,v in sums.items()} if valid else {},
            "silhouette_iou_all":sums["silhouette_iou"]/n,
            "equipment_iou_all":sums["equipment_iou"]/n},previews

def train(batch,output,epochs=25,batch_size=64,seed=729,threads=None,progress=None):
    if epochs<1 or batch_size<1 or not 0<=seed<2**32 or (threads is not None and threads<1):
        raise ValueError("invalid training configuration")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    meta=json.loads(read_small(Path(batch)/"batch.json"))
    training=load(batch,"train")
    validation=load(batch,"validation")
    families=lambda rows:{r[0]["input"]["attributes"]["category"] for r in rows}
    if families(training)&families(validation) or {r[0]["sample_id"] for r in training}&{r[0]["sample_id"] for r in validation}:
        raise ValueError("appearance split leakage")
    if threads is not None:
        torch.set_num_threads(threads)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    model=AppearanceModel()
    opt=torch.optim.AdamW(model.parameters(),lr=.001)
    x,y,c,mask=tensors(training)
    gen=torch.Generator().manual_seed(seed)
    history=[]
    start=time.perf_counter()
    for _ in range(epochs):
        model.train()
        total=0.
        for ix in torch.randperm(len(x),generator=gen).split(batch_size):
            opt.zero_grad(set_to_none=True)
            v,l=model(x[ix])
            loss=loss_function(v,l,y[ix],c[ix],mask[ix])
            if not torch.isfinite(loss):
                raise ValueError("nonfinite appearance loss")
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
    baseline,_=evaluate(validation,mean_baseline(training))
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-appearance-pilot-",dir=output.parent))
    try:
        np.savez_compressed(stage/"weights.npz",**{k:v.detach().cpu().numpy() for k,v in model.state_dict().items()})
        previews=[]
        for i,(sample_id,outfit,image) in enumerate(examples):
            name=f"prediction-{i:02d}.png"
            raw=encode(image)
            (stage/name).write_bytes(raw)
            previews.append({"sample_id":sample_id,"outfit":outfit,"image":name,"image_sha256":digest(raw)})
        report={"schema":SCHEMA,"contract":contract(),"hidden":[HIDDEN,HIDDEN],
                "evaluation":meta["evaluation"],"source_sha256":{s:meta["splits"][s]["sha256"] for s in ("train","validation")},
                "config":{"epochs":epochs,"batch_size":batch_size,"seed":seed,"threads":torch.get_num_threads(),"device":"cpu"},
                "torch":str(torch.__version__),"train_samples":len(training),"validation_samples":len(validation),
                "train_families":sorted(families(training)),"validation_families":sorted(families(validation)),
                "parameters":sum(p.numel() for p in model.parameters()),"training_loss":history,"training_seconds":seconds,
                "neural":neural,"style_mean_baseline":baseline,"predictions":previews,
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
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch",required=True)
    p.add_argument("--output",required=True)
    p.add_argument("--epochs",type=int,default=25)
    p.add_argument("--batch-size",type=int,default=64)
    p.add_argument("--seed",type=int,default=729)
    p.add_argument("--threads",type=int)
    a=p.parse_args()
    try:
        print(json.dumps(train(a.batch,a.output,a.epochs,a.batch_size,a.seed,a.threads),allow_nan=False))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        p.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
