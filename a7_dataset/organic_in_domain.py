"""Original in-domain organic corpus with disjoint global seed groups.

Separate from official family-OOD batches. Never opens an existing test split.
No training, network access, weights or automatic publication.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
from . import __version__
from .batch import digest, json_bytes
from .maps import encode
from .organic_batch import PROFILES, PROFILE_CONTRACTS
from .organic_export import FLAGS, require, read

SCHEMA="A7_ORGANIC_IN_DOMAIN_V1"
ROW="A7_ORGANIC_IN_DOMAIN_SAMPLE_V1"
PROTOCOL="seed_group_in_domain"
DEFAULT_PROFILES=("wood-v1","foliage-v1","rock-v1")
SPLITS=("train","validation")

def config(profiles,train_seeds,validation_seeds,per_family,size):
    profiles=tuple(profiles)
    require(profiles and len(set(profiles))==len(profiles) and all(p in PROFILES for p in profiles),
            "invalid profile selection")
    require("surface-v1" not in profiles or profiles==("surface-v1",),
            "legacy surface-v1 requires a separate corpus")
    require(not ({"wood-v1","wood-v2"}<=set(profiles) or {"foliage-v1","foliage-v2"}<=set(profiles)),
            "correlated renderer revisions require separate corpora")
    require(type(per_family) is int and per_family>0 and type(size) is int and 64<=size<=256,
            "invalid sample count or canvas")
    seeds={"train":list(train_seeds),"validation":list(validation_seeds)}
    for values in seeds.values():
        require(values and all(type(s) is int for s in values)
                and len(set(values))==len(values),"invalid or duplicate global seed group")
    require(not set(seeds["train"])&set(seeds["validation"]),"seed groups overlap")
    return {"profiles":list(profiles),"seeds":seeds,"per_family_per_seed":per_family,"size":size}

def schedule(cfg,split):
    for group in cfg["seeds"][split]:
        for profile in cfg["profiles"]:
            for family,official_split in PROFILES[profile].FAMILIES.items():
                if official_split!="train":
                    continue
                for index in range(cfg["per_family_per_seed"]):
                    yield profile,family,group,index

def sample(cfg,split,profile,family,group,index,generator):
    # Split is deliberately absent from the seed derivation. Moving a group
    # between splits cannot disguise a duplicate with a new seed.
    local=int(digest(json_bytes([SCHEMA,profile,family,group,index]))[:16],16)
    module=PROFILES[profile]
    recipe=module.recipe_for(family,local,cfg["size"])
    arrays=module.render(recipe)
    key=digest(json_bytes(recipe))
    encoded={k:encode(v) for k,v in arrays.items()}
    assets={k:{"path":f"{split}/assets/{key}-{k}.png","sha256":digest(v),"bytes":len(v)}
            for k,v in encoded.items()}
    row={"schema":ROW,"protocol":PROTOCOL,"sample_id":key,"split":split,"profile":profile,
         "input":{"kind":"organic","family":family,"canvas":cfg["size"]},
         "target":{"recipe":recipe},"rgba_sha256":digest(arrays["image"].tobytes()),
         "assets":assets,"material_labels":PROFILE_CONTRACTS[profile][2],
         "provenance":{"source":"original_analytic_formula","generator":generator,
                       "official_family_split":"train","global_seed":group,"local_seed":local,"index":index},
         **FLAGS}
    return row,encoded

def build(output,train_seeds,validation_seeds,per_family=1,size=96,profiles=DEFAULT_PROFILES):
    cfg=config(profiles,train_seeds,validation_seeds,per_family,size)
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-organic-domain-",dir=output.parent))
    ids,pixels,local_seeds=set(),set(),set()
    splits={}
    try:
        for split in SPLITS:
            (stage/split/"assets").mkdir(parents=True)
            h=sha256()
            count=0
            counts=Counter()
            with (stage/split/"samples.jsonl").open("wb") as stream:
                for args in schedule(cfg,split):
                    row,encoded=sample(cfg,split,*args,__version__)
                    key,pixel,seed=row["sample_id"],row["rgba_sha256"],row["provenance"]["local_seed"]
                    require(key not in ids and pixel not in pixels and seed not in local_seeds,
                            "duplicate recipe, raster or derived seed across corpus")
                    ids.add(key); pixels.add(pixel); local_seeds.add(seed)
                    for kind,raw in encoded.items():
                        (stage/row["assets"][kind]["path"]).write_bytes(raw)
                    line=json_bytes(row)+b"\n"
                    stream.write(line); h.update(line)
                    count+=1; counts[(row["profile"],row["input"]["family"])]+=1
            splits[split]={"path":split+"/samples.jsonl","sha256":h.hexdigest(),"count":count,
                           "family_counts":[{"profile":p,"family":f,"count":n} for (p,f),n in sorted(counts.items())]}
        report={"schema":SCHEMA,"protocol":PROTOCOL,"generator":__version__,"config":cfg,
                "config_sha256":digest(json_bytes(cfg)),"splits":splits,"count":len(ids),
                "cross_split_duplicates_checked":True,"official_test_accessed":False,
                "official_ood_compatible":False,**FLAGS}
        (stage/"corpus.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def verify_split(corpus,split):
    """Verify only the requested split. Never open the other manifest."""
    require(split in SPLITS,"in-domain corpus has no test split")
    root=Path(corpus).resolve()
    report=json.loads(read(root,"corpus.json"))
    require(report["schema"]==SCHEMA and report["protocol"]==PROTOCOL
            and set(report["splits"])==set(SPLITS) and isinstance(report["generator"],str)
            and all(report.get(k) is v for k,v in FLAGS.items())
            and report["official_test_accessed"] is False
            and report["official_ood_compatible"] is False,"invalid in-domain corpus")
    cfg=report["config"]
    expected=config(cfg["profiles"],cfg["seeds"]["train"],cfg["seeds"]["validation"],
                    cfg["per_family_per_seed"],cfg["size"])
    require(cfg==expected and digest(json_bytes(cfg))==report["config_sha256"],"invalid corpus configuration")
    meta=report["splits"][split]
    require(meta["path"]==split+"/samples.jsonl","unexpected manifest path")
    p=root/meta["path"]
    require(p.resolve().is_relative_to(root) and not p.is_symlink(),"unsafe manifest")
    args=iter(schedule(cfg,split))
    seen,pixels,local_seeds=set(),set(),set()
    counts=Counter()
    h=sha256()
    with p.open("rb") as stream:
        for line in stream:
            h.update(line)
            nxt=next(args,None)
            require(nxt is not None,"unexpected sample index")
            row,encoded=sample(cfg,split,*nxt,report["generator"])
            require(json_bytes(json.loads(line))==json_bytes(row),"sample differs from seed schedule")
            key,pixel,seed=row["sample_id"],row["rgba_sha256"],row["provenance"]["local_seed"]
            require(key not in seen and pixel not in pixels and seed not in local_seeds,"duplicate sample")
            seen.add(key); pixels.add(pixel); local_seeds.add(seed)
            counts[(row["profile"],row["input"]["family"])]+=1
            for kind,raw in encoded.items():
                require(read(root,row["assets"][kind]["path"])==raw,"asset differs from recipe")
    require(next(args,None) is None and h.hexdigest()==meta["sha256"] and len(seen)==meta["count"]
            and meta["family_counts"]==[{"profile":p,"family":f,"count":n} for (p,f),n in sorted(counts.items())],
            "selected split integrity mismatch")
    return {"schema":"A7_ORGANIC_IN_DOMAIN_VERIFICATION_V1","protocol":PROTOCOL,
            "split":split,"count":len(seen),"manifest_sha256":h.hexdigest(),
            "config_sha256":report["config_sha256"],"other_manifest_read":False,
            "official_test_accessed":False,**FLAGS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    b=sub.add_parser("build")
    b.add_argument("--output",required=True)
    b.add_argument("--train-seeds",nargs="+",type=int,required=True)
    b.add_argument("--validation-seeds",nargs="+",type=int,required=True)
    b.add_argument("--per-family-per-seed",type=int,default=1)
    b.add_argument("--size",type=int,default=96)
    b.add_argument("--profiles",nargs="+",choices=tuple(PROFILES),default=DEFAULT_PROFILES)
    v=sub.add_parser("verify")
    v.add_argument("--corpus",required=True)
    v.add_argument("--split",choices=SPLITS,required=True)
    a=p.parse_args()
    try:
        result=(build(a.output,a.train_seeds,a.validation_seeds,a.per_family_per_seed,a.size,a.profiles)
                if a.action=="build" else verify_split(a.corpus,a.split))
        print(json.dumps(result))
    except (ValueError,OSError,TypeError,KeyError,OverflowError) as exc:
        p.exit(2,f"organic in-domain rejected: {exc}\n")

if __name__=="__main__":
    main()
