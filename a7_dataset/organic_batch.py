"""Stream original organic recipes and supervision maps by formula family."""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
from PIL import Image
from . import __version__
from .batch import digest,json_bytes
from .maps import encode
from . import organic, organic_wood, organic_foliage, organic_rock, organic_wood_v2, organic_foliage_v2
from .organic import FAMILIES,recipe_for,render

PROFILES={"surface-v1":organic,"wood-v1":organic_wood,"foliage-v1":organic_foliage,"rock-v1":organic_rock,"wood-v2":organic_wood_v2,"foliage-v2":organic_foliage_v2}
PROFILE_CONTRACTS={
    "wood-v2":("A7_ORGANIC_WOOD_BATCH_V2","A7_ORGANIC_WOOD_SAMPLE_V2",{"background":0,"bark":1,"cut":2}),
    "foliage-v2":("A7_ORGANIC_FOLIAGE_BATCH_V2","A7_ORGANIC_FOLIAGE_SAMPLE_V2",{"background":0,"stem":1,"leaf":2,"vein":3}),
    "rock-v1":("A7_ORGANIC_ROCK_BATCH_V1","A7_ORGANIC_ROCK_SAMPLE_V1",{"background":0,"stone":1,"moss":2}),
    "surface-v1":("A7_ORGANIC_BATCH_V1","A7_ORGANIC_SAMPLE_V1",{"background":0,"base":1,"accent":2}),
    "wood-v1":("A7_ORGANIC_WOOD_BATCH_V1","A7_ORGANIC_WOOD_SAMPLE_V1",{"background":0,"bark":1,"cut":2}),
    "foliage-v1":("A7_ORGANIC_FOLIAGE_BATCH_V1","A7_ORGANIC_FOLIAGE_SAMPLE_V1",{"background":0,"stem":1,"leaf":2,"vein":3}),
}

SCHEMA="A7_ORGANIC_BATCH_V1"

def generate(output,count,seed,size=96,recipes_only=False,review=False,profile="surface-v1"):
    if profile not in PROFILES:
        raise ValueError("unknown organic profile")
    module=PROFILES[profile]
    families=module.FAMILIES
    schema,sample_schema,material_labels=PROFILE_CONTRACTS[profile]
    if (type(count) is not int or count<len(families) or type(seed) is not int
            or type(size) is not int or not 64<=size<=256 or type(recipes_only) is not bool
            or type(review) is not bool or (review and recipes_only)):
        raise ValueError("invalid organic batch configuration")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-organic-",dir=output.parent))
    hashes={s:sha256() for s in ("train","validation","test")}
    counts=Counter()
    ids=set()
    pixels=set()
    examples=[]
    try:
        if not recipes_only:
            (stage/"assets").mkdir()
        with ExitStack() as stack:
            streams={s:stack.enter_context((stage/(s+".jsonl")).open("wb")) for s in hashes}
            for i in range(count):
                family=tuple(families)[i%len(families)]
                split=families[family]
                local=int(digest(json_bytes([schema,seed,i,family]))[:16],16)
                recipe=module.recipe_for(family,local,size)
                arrays=module.render(recipe)
                key=digest(json_bytes(recipe))
                pixel=digest(arrays["image"].tobytes())
                if key in ids or pixel in pixels:
                    raise ValueError("duplicate organic recipe or raster")
                ids.add(key);pixels.add(pixel)
                assets={}
                if not recipes_only:
                    for kind,array in arrays.items():
                        rel=f"assets/{key}-{kind}.png"
                        raw=encode(array)
                        (stage/rel).write_bytes(raw)
                        assets[kind]={"path":rel,"sha256":digest(raw)}
                row={"schema":sample_schema,"sample_id":key,"split":split,
                     "input":{"kind":"organic","family":family,"canvas":size},
                     "target":{"recipe":recipe},"assets":assets,
                     "rgba_sha256":pixel,"provenance":{"source":"original_analytic_formula",
                     "generator":__version__,"global_seed":seed,"local_seed":local,"index":i},
                     "training_approved":False,"art_approved":False}
                line=json_bytes(row)+b"\n"
                streams[split].write(line);hashes[split].update(line);counts[split]+=1
                # Only training examples are used for the development review sheet.
                if review and split=="train" and len(examples)<12:
                    examples.append(Image.fromarray(arrays["image"]))
        report={"schema":schema,"generator":__version__,"count":count,"seed":seed,"size":size,
                "recipes_only":recipes_only,"evaluation":"held_out_formula_families",
                "families":families,"material_labels":material_labels,
                "splits":{s:{"count":counts[s],"sha256":h.hexdigest()} for s,h in hashes.items()},
                "art_approved":False,"training_approved":False}
        if review:
            cols=min(4,len(examples))
            rows=(len(examples)+cols-1)//cols
            sheet=Image.new("RGBA",(cols*size,rows*size),(36,39,43,255))
            for i,im in enumerate(examples):
                sheet.alpha_composite(im,((i%cols)*size,(i//cols)*size))
            sheet.save(stage/"train-review.png")
            report["review"]={"path":"train-review.png","sha256":digest((stage/"train-review.png").read_bytes()),
                              "count":len(examples),"split":"train"}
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
    p.add_argument("--count",type=int,required=True)
    p.add_argument("--seed",type=int,default=729)
    p.add_argument("--size",type=int,default=96)
    p.add_argument("--recipes-only",action="store_true")
    p.add_argument("--review",action="store_true")
    p.add_argument("--profile",choices=tuple(PROFILES),default="surface-v1")
    a=p.parse_args()
    try:
        print(json.dumps(generate(a.output,a.count,a.seed,a.size,a.recipes_only,a.review,a.profile)))
    except (ValueError,OSError,TypeError,KeyError) as exc:
        p.exit(2,f"organic batch rejected: {exc}\n")

if __name__=="__main__":
    main()
