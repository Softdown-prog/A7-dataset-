"""Independent streamed anatomy dataset with exact labels and provenance."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
import numpy as np

from . import __version__
from .anatomy import FAMILIES,generate_recipe,assemble,condition,PARENTS
from .batch import digest,json_bytes
from .maps import encode

SCHEMA="A7_ANATOMY_BATCH_V1"

def recipe_for(seed,index,size):
    family=tuple(FAMILIES)[index%len(FAMILIES)]
    local=int(digest(f"anatomy-v1:{seed}:{index}:{family}".encode())[:16],16)
    return local,generate_recipe(family,local,size)

def generate(output,count,seed,size=96,recipes_only=False,progress=None):
    if type(count) is not int or count<len(FAMILIES) or type(seed) is not int or type(size) is not int or not 64<=size<=256:
        raise ValueError("invalid anatomy batch configuration")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-anatomy-",dir=output.parent))
    splits=Counter()
    families=Counter()
    ids=set()
    pixels=set()
    hashes={s:sha256() for s in ("train","validation","test")}
    try:
        if not recipes_only:
            (stage/"images").mkdir()
            (stage/"maps").mkdir()
        from contextlib import ExitStack
        with ExitStack() as stack:
            streams={s:stack.enter_context((stage/(s+".jsonl")).open("wb")) for s in hashes}
            for i in range(count):
                local,recipe=recipe_for(seed,i,size)
                key=digest(json_bytes(recipe))
                if key in ids:
                    raise ValueError("duplicate anatomy recipe")
                ids.add(key)
                family=recipe["family"]
                split=FAMILIES[family]
                row={"schema":"A7_ANATOMY_SAMPLE_V1","sample_id":key,"split":split,
                     "input":{"language":"pt-BR","instruction":f"Crie um humanoide estilizado de proporção {family}, vista frontal, em {size} px.",
                              "attributes":condition(recipe)},
                     "target":{"recipe":recipe},"provenance":{"source":"original_analytic_formula",
                     "generator":__version__,"global_seed":seed,"local_seed":local,"index":i},"assets":{}}
                if not recipes_only:
                    h,mask,norm,labels,rgba=assemble(recipe,shaded=True)
                    pixel_key=digest(rgba.tobytes())
                    if pixel_key in pixels:
                        raise ValueError("duplicate anatomy raster")
                    pixels.add(pixel_key)
                    depth=np.zeros(mask.shape,dtype=np.uint16)
                    depth[mask]=np.rint(np.clip(h[mask],0,1)*65535).astype(np.uint16)
                    normals=np.zeros((*mask.shape,4),dtype=np.uint8)
                    normals[mask,:3]=np.rint(np.clip((norm[mask]+1)*127.5,0,255)).astype(np.uint8)
                    normals[mask,3]=255
                    for kind,array in (("image",rgba),("mask",mask.astype(np.uint8)*255),
                                       ("depth",depth),("normal",normals),("parts",labels)):
                        rel=f"{'images' if kind=='image' else 'maps'}/{key}-{kind}.png"
                        raw=encode(array)
                        (stage/rel).write_bytes(raw)
                        row["assets"][kind]={"path":rel,"sha256":digest(raw)}
                line=json_bytes(row)+b"\n"
                streams[split].write(line)
                hashes[split].update(line)
                splits[split]+=1
                families[family]+=1
                if progress is not None:
                    progress(i+1,count)
        report={"schema":SCHEMA,"generator":__version__,"seed":seed,"size":size,"count":count,
                "recipes_only":recipes_only,"families":dict(families),
                "splits":{s:{"count":splits[s],"sha256":hashes[s].hexdigest()} for s in hashes},
                "part_labels":{str(i):role for i,role in enumerate(PARENTS,1)},
                "evaluation":"held_out_proportion_families",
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
    parser=argparse.ArgumentParser(description="Generate independent synthetic humanoid anatomy dataset")
    parser.add_argument("--output",required=True)
    parser.add_argument("--count",type=int,required=True)
    parser.add_argument("--seed",type=int,default=729)
    parser.add_argument("--size",type=int,default=96)
    parser.add_argument("--recipes-only",action="store_true")
    a=parser.parse_args()
    try:
        print(json.dumps(generate(a.output,a.count,a.seed,a.size,a.recipes_only)))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
