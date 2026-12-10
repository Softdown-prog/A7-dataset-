"""Geometry-first supervised corpus: structured commands, no RGB or PNG rendering."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
from . import __version__, anatomy, composition, geometry, commands
from .batch import recipe_for as base_recipe, digest, json_bytes
from .organic_batch import PROFILES as ORGANIC

SCHEMA = "A7_GEOMETRY_FIRST_CORPUS_V1"
ROW = "A7_GEOMETRY_FIRST_SAMPLE_V1"
PROGRAM = "A7_GEOMETRY_PROGRAM_V1"
PROTOCOL = "geometry_only_seed_group_in_domain"
SPLITS = ("train", "validation")
FLAGS = {"art_approved": False, "training_approved": False}
DEFAULT = ("extended", "objects-v2", "anatomy-v1", "wood-v1", "foliage-v1", "rock-v1")
FAMILIES = {"extended": geometry.EXTENDED_SPLITS, "objects-v2": geometry.OBJECT_SPLITS,
            "anatomy-v1": anatomy.FAMILIES,
            **{p: ORGANIC[p].FAMILIES for p in ("wood-v1","foliage-v1","rock-v1","wood-v2","foliage-v2")}}
# Fields are explicit, never remove colors by guessing field names.
SHAPE = ("formula","size","center","rx","ry","depth","angle")
PARAMS = {
    "wood": ("angle","width","length","depth","bend","detail","branches"),
    "foliage": ("angle","spread","leaf_width","leaf_length","depth","branches","leaves_per_branch","detail"),
    "rock": ("rx","ry","angle","depth","irregularity","roughness","moss_coverage","moss_relief","edge_softness"),
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def config(profiles, train, validation, count, size):
    profiles = list(profiles)
    require(profiles and len(set(profiles)) == len(profiles)
            and all(p in FAMILIES for p in profiles), "unknown or duplicate profile")
    for prefix in ("wood","foliage"):
        require(sum(p.startswith(prefix+"-") for p in profiles)<=1, "mixed revisions of organic family")
    seeds = {"train": list(train), "validation": list(validation)}
    for values in seeds.values():
        require(values and all(type(s) is int for s in values)
                and len(set(values))==len(values), "invalid seed groups")
    require(not set(seeds["train"]) & set(seeds["validation"]), "seed leakage")
    require(type(count) is int and count>0 and type(size) is int and 64<=size<=256,
            "invalid count or canvas")
    return {"profiles":profiles,"seeds":seeds,"per_family_per_seed":count,"size":size}

def schedule(cfg, split):
    for group in cfg["seeds"][split]:
        for profile in cfg["profiles"]:
            for family, official in FAMILIES[profile].items():
                if official == "train":
                    for index in range(cfg["per_family_per_seed"]):
                        yield profile,family,group,index

def original(profile, family, group, index, size):
    # No split in derivation; moving a group cannot create a new identity.
    seed = int(digest(json_bytes([SCHEMA,profile,family,group,index]))[:16],16)
    if profile in ("extended","objects-v2"):
        families = tuple(FAMILIES[profile])
        local, recipe = base_recipe(seed, families.index(family)+index*len(families), size, profile)
        if profile == "extended":
            commands.validate_primitive(recipe)
            _,mask = geometry.surface(recipe)
            require(mask.any() and not mask[[0,-1],:].any() and not mask[:,[0,-1]].any(),
                    "empty or clipped primitive")
        else:
            composition.assemble(recipe, shaded=False)
        return local,recipe,"support_and_contacts" if profile=="objects-v2" else "support"
    if profile=="anatomy-v1":
        recipe=anatomy.generate_recipe(family,seed,size)
        anatomy.assemble(recipe,shaded=False)
        return seed,recipe,"support_and_contacts"
    module=ORGANIC[profile]
    recipe=module.recipe_for(family,seed,size)
    # Organic V1/V2 generators validate parameters; their renderers combine
    # geometry and color. Do not call those renderers during stage one.
    return seed,recipe,"recipe_parameters_only"

def shape(p):
    return {k:p[k] for k in SHAPE if k in p}

def program(profile, family, recipe):
    ops=[]
    def emit(op,params):
        ops.append({"op":op,"params":params})
    if profile=="extended":
        emit("surface",shape(recipe))
    elif profile in ("objects-v2","anatomy-v1"):
        header={"family":family,"size":recipe["size"]}
        for k in ("version","variant","view","depth"):
            if k in recipe:
                header[k]=recipe[k]
        emit("begin_assembly",header)
        for part in recipe["parts"]:
            p={"id":part["id"],"parent":part["parent"],"primitive":shape(part["primitive"])}
            if "anchor" in part:
                p["anchor"]=part["anchor"]
            emit("add_part",p)
        for joint in recipe.get("joints",recipe.get("sockets",[])):
            emit("contact",joint)
        emit("end_assembly",{})
    else:
        prefix=profile.split("-")[0]
        emit("organic_formula",{"schema":recipe["schema"],"family":family,"size":recipe["size"],
                                **{k:recipe[k] for k in PARAMS[prefix]}})
        if prefix=="foliage":
            # Actual authored hierarchy, not guessed hidden structure from PNG.
            for node in ORGANIC[profile].hierarchy(recipe):
                emit("hierarchy_node",node)
    return {"schema":PROGRAM,"commands":ops}

def sample(cfg,split,profile,family,group,index):
    local,recipe,check=original(profile,family,group,index,cfg["size"])
    target=program(profile,family,recipe)
    return {"schema":ROW,"protocol":PROTOCOL,"split":split,
            "sample_id":digest(json_bytes(target)),
            "input":{"profile":profile,"family":family,"canvas":cfg["size"]},
            "target":target,
            "replay":{"recipe_sha256":digest(json_bytes(recipe)),"local_seed":local,
                      "global_seed":group,"index":index},
            "validation_scope":check,**FLAGS}

def build(output,train,validation,count=1,size=96,profiles=DEFAULT):
    cfg=config(profiles,train,validation,count,size)
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-geometry-first-",dir=output.parent))
    seen,source=set(),set()
    manifests={}
    try:
        for split in SPLITS:
            counts=Counter(); h=sha256(); n=0
            with (stage/(split+".jsonl")).open("wb") as stream:
                for args in schedule(cfg,split):
                    row=sample(cfg,split,*args)
                    key=row["sample_id"]; origin=row["replay"]["recipe_sha256"]
                    require(key not in seen and origin not in source,
                            "duplicate geometry program or source recipe across corpus")
                    seen.add(key);source.add(origin)
                    line=json_bytes(row)+b"\n";stream.write(line);h.update(line)
                    counts[(row["input"]["profile"],row["input"]["family"])]+=1;n+=1
            manifests[split]={"path":split+".jsonl","count":n,"sha256":h.hexdigest(),
                              "family_counts":[{"profile":p,"family":f,"count":c}
                                               for (p,f),c in sorted(counts.items())]}
        report={"schema":SCHEMA,"protocol":PROTOCOL,"generator":__version__,
                "config":cfg,"config_sha256":digest(json_bytes(cfg)),"splits":manifests,
                "count":len(seen),"rgb_rendered":False,"png_written":False,
                "official_test_accessed":False,"program_duplicates_checked":True,
                "raster_duplicates_checked":False,**FLAGS}
        (stage/"corpus.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def verify(root,split):
    require(split in SPLITS,"no test split in geometry-first corpus")
    root=Path(root).resolve()
    def safe(name):
        p=root/name
        require(not p.is_symlink() and p.resolve().is_relative_to(root),"unsafe path")
        return p
    report=json.loads(safe("corpus.json").read_bytes())
    require(report["schema"]==SCHEMA and report["protocol"]==PROTOCOL
            and report["generator"]==__version__
            and set(report["splits"])==set(SPLITS)
            and all(report.get(k) is v for k,v in {**FLAGS,"rgb_rendered":False,
                "png_written":False,"official_test_accessed":False,
                "program_duplicates_checked":True,"raster_duplicates_checked":False}.items()),
            "invalid or incompatible corpus")
    cfg=report["config"]
    require(cfg==config(cfg["profiles"],cfg["seeds"]["train"],cfg["seeds"]["validation"],
                       cfg["per_family_per_seed"],cfg["size"])
            and digest(json_bytes(cfg))==report["config_sha256"],"config mismatch")
    meta=report["splits"][split]
    require(meta["path"]==split+".jsonl","invalid manifest path")
    seq=iter(schedule(cfg,split));h=sha256();seen=set();counts=Counter()
    with safe(meta["path"]).open("rb") as stream:
        for line in stream:
            h.update(line);args=next(seq,None)
            require(args is not None,"unexpected sample")
            row=sample(cfg,split,*args)
            require(line==json_bytes(row)+b"\n","row differs from deterministic recipe")
            require(row["sample_id"] not in seen,"duplicate program")
            seen.add(row["sample_id"])
            counts[(row["input"]["profile"],row["input"]["family"])]+=1
    require(next(seq,None) is None and len(seen)==meta["count"]
            and h.hexdigest()==meta["sha256"]
            and meta["family_counts"]==[{"profile":p,"family":f,"count":n}
                                        for (p,f),n in sorted(counts.items())],
            "manifest integrity mismatch")
    return {"split":split,"count":len(seen),"manifest_sha256":h.hexdigest(),
            "other_manifest_read":False,"rgb_rendered":False,**FLAGS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build")
    b.add_argument("--output",required=True)
    b.add_argument("--train-seeds",type=int,nargs="+",required=True)
    b.add_argument("--validation-seeds",type=int,nargs="+",required=True)
    b.add_argument("--per-family-per-seed",type=int,default=1)
    b.add_argument("--size",type=int,default=96)
    b.add_argument("--profiles",nargs="+",choices=tuple(FAMILIES),default=DEFAULT)
    v=sub.add_parser("verify")
    v.add_argument("--corpus",required=True)
    v.add_argument("--split",choices=SPLITS,required=True)
    a=p.parse_args()
    try:
        r=build(a.output,a.train_seeds,a.validation_seeds,a.per_family_per_seed,a.size,a.profiles) if a.command=="build" else verify(a.corpus,a.split)
        print(json.dumps(r))
    except (ValueError,OSError,KeyError,TypeError,OverflowError) as e:
        p.exit(2,f"geometry-first rejected: {e}\n")

if __name__=="__main__":
    main()
