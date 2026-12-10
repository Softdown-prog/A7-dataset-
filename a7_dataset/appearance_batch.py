"""Stream original character appearance recipes with grouped proportions."""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
import numpy as np
from . import __version__
from .anatomy import FAMILIES,condition
from .character_appearance import STYLES,make_sample,render_sample
from .batch import digest,json_bytes
from .maps import encode

SCHEMA="A7_APPEARANCE_BATCH_V1"
SCHEDULE=tuple((f,s) for f in FAMILIES for s in STYLES)

def sample(seed,index,size):
    family,style=SCHEDULE[index%len(SCHEDULE)]
    local=int(digest(f"appearance-v1:{seed}:{index}".encode())[:16],16)
    body,rig,base,outfit=make_sample(family,style,local,size)
    rgba,mask,parts,equipment,dressed=render_sample(body,rig,base,outfit)
    target={"body":body,"rig":rig,"appearance":base,"outfit":outfit}
    key=digest(json_bytes(target))
    row={"schema":"A7_APPEARANCE_SAMPLE_V1","sample_id":key,"split":FAMILIES[family],
         "input":{"language":"pt-BR","instruction":f"Crie um personagem {style}, proporção {family}, frontal, {size} px.",
                  "attributes":{**condition(body),"style":style}},
         "target":target,"provenance":{"source":"original_analytic_formula","generator":__version__,
                   "global_seed":seed,"local_seed":local,"index":index},"assets":{}}
    return row,{"image":rgba,"body_mask":mask.astype(np.uint8)*255,
                "parts":parts,"equipment_mask":equipment.astype(np.uint8)*255}

def generate(output,count,seed,size=96,recipes_only=False,progress=None):
    if (type(count) is not int or count<len(SCHEDULE) or type(seed) is not int
            or type(size) is not int or not 64<=size<=256 or type(recipes_only) is not bool):
        raise ValueError("invalid appearance configuration")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-appearance-",dir=output.parent))
    hashes={s:sha256() for s in ("train","validation","test")}
    counts=Counter()
    groups={s:Counter() for s in hashes}
    ids=set()
    body_ids={}
    pixels=set()
    try:
        if not recipes_only:
            (stage/"images").mkdir()
            (stage/"maps").mkdir()
        with ExitStack() as stack:
            streams={s:stack.enter_context((stage/(s+".jsonl")).open("wb")) for s in hashes}
            for i in range(count):
                row,maps=sample(seed,i,size)
                key,split=row["sample_id"],row["split"]
                body_key=digest(json_bytes(row["target"]["rig"]))
                if key in ids or body_ids.setdefault(body_key,split)!=split:
                    raise ValueError("duplicate sample or rig leakage")
                ids.add(key)
                pixel_key=digest(maps["image"].tobytes())
                if pixel_key in pixels:
                    raise ValueError("duplicate appearance raster")
                pixels.add(pixel_key)
                if not recipes_only:
                    for kind,array in maps.items():
                        rel=f"{'images' if kind=='image' else 'maps'}/{key}-{kind}.png"
                        raw=encode(array)
                        (stage/rel).write_bytes(raw)
                        row["assets"][kind]={"path":rel,"sha256":digest(raw)}
                line=json_bytes(row)+b"\n"
                streams[split].write(line)
                hashes[split].update(line)
                counts[split]+=1
                groups[split][row["input"]["attributes"]["style"]]+=1
                if progress is not None:
                    progress(i+1,count)
        report={"schema":SCHEMA,"generator":__version__,"seed":seed,"size":size,
                "count":count,"recipes_only":recipes_only,
                "evaluation":"held_out_proportion_families",
                "splits":{s:{"count":counts[s],"sha256":h.hexdigest(),"styles":dict(groups[s])} for s,h in hashes.items()},
                "art_approved":False,"training_approved":False}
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
    p.add_argument("--output",required=True)
    p.add_argument("--count",required=True,type=int)
    p.add_argument("--seed",type=int,default=729)
    p.add_argument("--size",type=int,default=96)
    p.add_argument("--recipes-only",action="store_true")
    a=p.parse_args()
    try:
        print(json.dumps(generate(a.output,a.count,a.seed,a.size,a.recipes_only)))
    except (ValueError,OSError,TypeError,KeyError) as exc:
        p.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
