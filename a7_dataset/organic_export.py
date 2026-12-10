"""Portable verified organic supervision, one split at a time, no trainer."""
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

SCHEMA = "A7_ORGANIC_SUPERVISION_V1"
ROW = "A7_ORGANIC_SUPERVISION_SAMPLE_V1"
SPLITS = ("train", "validation", "test")
FLAGS = {"art_approved": False, "training_approved": False}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def read(root, relative):
    path = root / relative
    require(path.resolve().is_relative_to(root) and not path.is_symlink(),
            "unsafe batch path")
    return path.read_bytes()

def metadata(root):
    raw = read(root, "batch.json")
    meta = json.loads(raw)
    profiles = [p for p,c in PROFILE_CONTRACTS.items() if c[0]==meta["schema"]]
    require(len(profiles)==1, "unsupported organic batch")
    p = profiles[0]
    module = PROFILES[p]
    require(meta["families"]==module.FAMILIES and
            meta["material_labels"]==PROFILE_CONTRACTS[p][2] and
            meta["evaluation"]=="held_out_formula_families", "incorrect organic domain")
    require(type(meta["count"]) is int and meta["count"]>=len(module.FAMILIES)
            and type(meta["size"]) is int and 64<=meta["size"]<=256
            and type(meta["seed"]) is int and type(meta["recipes_only"]) is bool
            and isinstance(meta["generator"],str)
            and set(meta["splits"])==set(SPLITS)
            and all(meta.get(k) is v for k,v in FLAGS.items()),"invalid batch metadata")
    schedule=tuple(module.FAMILIES)
    expected=Counter(module.FAMILIES[schedule[i%len(schedule)]] for i in range(meta["count"]))
    require(all(meta["splits"][s]["count"]==expected[s] for s in SPLITS),
            "split counts differ from schedule")
    return p,meta,digest(raw)

def verified_rows(root, profile, meta, split):
    module=PROFILES[profile]
    batch_schema,sample_schema,_=PROFILE_CONTRACTS[profile]
    families=tuple(module.FAMILIES)
    indices=(i for i in range(meta["count"]) if module.FAMILIES[families[i%len(families)]]==split)
    raw_hash=sha256()
    count=0
    path=root/(split+".jsonl")
    require(path.resolve().is_relative_to(root) and not path.is_symlink(),"unsafe manifest")
    with path.open("rb") as stream:
        for line in stream:
            raw_hash.update(line)
            i=next(indices,None)
            require(i is not None,"unexpected sample index")
            family=families[i%len(families)]
            seed=int(digest(json_bytes([batch_schema,meta["seed"],i,family]))[:16],16)
            recipe=module.recipe_for(family,seed,meta["size"])
            arrays=module.render(recipe)
            key=digest(json_bytes(recipe))
            pixel=digest(arrays["image"].tobytes())
            encoded={k:encode(v) for k,v in arrays.items()}
            expected_assets={} if meta["recipes_only"] else {
                kind:{"path":f"assets/{key}-{kind}.png","sha256":digest(data)}
                for kind,data in encoded.items()}
            expected={"schema":sample_schema,"sample_id":key,"split":split,
                      "input":{"kind":"organic","family":family,"canvas":meta["size"]},
                      "target":{"recipe":recipe},"assets":expected_assets,"rgba_sha256":pixel,
                      "provenance":{"source":"original_analytic_formula","generator":meta["generator"],
                                    "global_seed":meta["seed"],"local_seed":seed,"index":i},**FLAGS}
            require(json_bytes(json.loads(line))==json_bytes(expected),
                    "sample differs from deterministic schedule: "+str(i))
            for kind,asset in expected_assets.items():
                require(read(root,asset["path"])==encoded[kind],
                        "source map differs from recipe: "+kind)
            count+=1
            yield expected,encoded
    require(next(indices,None) is None and count==meta["splits"][split]["count"]
            and raw_hash.hexdigest()==meta["splits"][split]["sha256"],
            "selected manifest integrity mismatch")

def export(batches,output,split="train",final_test=False):
    require(split in SPLITS and (split!="test" or final_test is True),
            "test requires explicit final-test authorization")
    require(not final_test or split=="test","final-test is only valid for test")
    roots=[Path(p).resolve() for p in batches]
    require(bool(roots) and len(set(roots))==len(roots),"duplicate or empty batch list")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-organic-supervision-",dir=output.parent))
    ids,pixels=set(),set()
    counts=Counter()
    sources=[]
    selected_profiles=set()
    h=sha256()
    try:
        (stage/"assets").mkdir()
        with (stage/"samples.jsonl").open("wb") as stream:
            for root in roots:
                profile,meta,meta_sha=metadata(root)
                selected_profiles.add(profile)
                require(not ({"wood-v1","wood-v2"}<=selected_profiles or
                             {"foliage-v1","foliage-v2"}<=selected_profiles),
                        "correlated renderer revisions require separate exports")
                source={"profile":profile,"batch_sha256":meta_sha,
                        "manifest_sha256":meta["splits"][split]["sha256"],
                        "generator":meta["generator"],"seed":meta["seed"],
                        "source_count":meta["count"],"selected_count":meta["splits"][split]["count"],
                        "recipes_only":meta["recipes_only"]}
                sources.append(source)
                for row,encoded in verified_rows(root,profile,meta,split):
                    key=row["sample_id"]; pixel=row["rgba_sha256"]
                    require(key not in ids and pixel not in pixels,"duplicate selected recipe or raster")
                    ids.add(key); pixels.add(pixel)
                    assets={}
                    for kind,raw in encoded.items():
                        relative=f"assets/{key}-{kind}.png"
                        (stage/relative).write_bytes(raw)
                        assets[kind]={"path":relative,"sha256":digest(raw),"bytes":len(raw)}
                    record={"schema":ROW,"sample_id":key,"split":split,"profile":profile,
                            "input":row["input"],"target":row["target"],
                            "rgba_sha256":pixel,"assets":assets,
                            "provenance":{**row["provenance"],"batch_sha256":meta_sha,
                                          "manifest_sha256":source["manifest_sha256"]},
                            "material_labels":PROFILE_CONTRACTS[profile][2],**FLAGS}
                    line=json_bytes(record)+b"\n"
                    stream.write(line); h.update(line)
                    counts[(profile,row["input"]["family"])]+=1
        require(bool(ids),"selected split is empty")
        report={"schema":SCHEMA,"generator":__version__,"split":split,"count":len(ids),
                "samples_sha256":h.hexdigest(),"sources":sources,
                "family_counts":[{"profile":p,"family":f,"count":n} for (p,f),n in sorted(counts.items())],
                "evaluation":"held_out_formula_families_per_profile",
                "other_split_manifests_read":False,"test_accessed":split=="test",
                "source_assets_verified":True,"maps_regenerated":True,**FLAGS}
        (stage/"supervision.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("batches",nargs="+")
    p.add_argument("--output",required=True)
    p.add_argument("--split",choices=SPLITS,default="train")
    p.add_argument("--final-test",action="store_true")
    a=p.parse_args()
    try:
        print(json.dumps(export(a.batches,a.output,a.split,a.final_test)))
    except (OSError,ValueError,KeyError,TypeError,OverflowError) as e:
        p.exit(2,f"organic supervision rejected: {e}\n")

if __name__=="__main__":
    main()
