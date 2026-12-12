"""Bounded, resumable geometry shard generation and disk-backed exact audit.

Single writer per output directory. No automatic training or dispatch.
"""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from .foundation_geometry import canonical,digest,require,FLAGS,SPLITS

SCHEMA="A7_SHARD_PLAN_V1"
RECEIPT="A7_SHARD_RECEIPT_V1"
AUDIT="A7_SHARD_AUDIT_V1"
REGISTRY={"foundations":"foundation_geometry","transforms":"geometry_transforms","relations":"geometry_relations","volume":"geometry_volume","assemblies":"geometry_assemblies","articulation":"geometry_articulation","contours":"geometry_contours","vegetation":"geometry_vegetation","relief":"geometry_relief","composition":"geometry_composition","union_contours":"geometry_union_contours","offsets":"geometry_offsets","bezier_contacts":"geometry_bezier_contacts","curved_cutouts":"geometry_curved_cutouts","smoothing":"geometry_smoothing","fantasy_bows":"geometry_fantasy_bows","inventory_icons":"geometry_inventory_icons","fantasy_staffs":"geometry_fantasy_staffs"}
REGISTRY["staff_edits"]="geometry_staff_edits"
MAX_SHARD=10000
MAX_SHARDS=1000000

def module_for(name):
    require(isinstance(name,str) and name in REGISTRY,"unknown generator")
    return importlib.import_module("."+REGISTRY[name],__package__)

def splits_for(m):
    return getattr(m,"SHARD_SPLITS",SPLITS)

def families_for(m,split):
    return m.shard_families(split) if hasattr(m,"shard_families") else m.FAMILIES

def checked(spec):
    require(isinstance(spec,dict) and set(spec)=={"schema","generator","request","shard_size"}
            and spec["schema"]==SCHEMA,"invalid shard plan")
    m=module_for(spec["generator"]);q=m.config(spec["request"])
    size=spec["shard_size"]
    require(type(size) is int and 1<=size<=MAX_SHARD,"invalid shard size")
    total=sum(len(q[s+"_seeds"])*len(families_for(m,s)) for s in splits_for(m))*(
        (q["per_family_per_seed"]+size-1)//size)
    require(total<=MAX_SHARDS,"too many shards")
    return m

def identity(spec):
    m=checked(spec)
    # Pin source bytes of the full package to catch transitive changes.
    root=Path(__file__).resolve().parent
    hashes={p.name:digest(p.read_bytes()) for p in sorted(root.glob("*.py"))}
    return {"plan":spec,"plan_sha256":digest(canonical(spec)),
            "package_sha256":digest(canonical(hashes)),
            "python":list(sys.version_info[:3]),"families":list(m.FAMILIES)}

def descriptors(spec,split=None):
    m=checked(spec);q=spec["request"];n=q["per_family_per_seed"];size=spec["shard_size"]
    require(split is None or split in splits_for(m),"invalid split")
    for s in splits_for(m):
        if split is not None and s!=split: continue
        for g in q[s+"_seeds"]:
            for family in families_for(m,s):
                for start in range(0,n,size):
                    d={"split":s,"seed_group":g,"family":family,
                       "start":start,"stop":min(start+size,n)}
                    yield {**d,"id":digest(canonical(d))}

def path_for(root,name):
    p=root/name
    require(not p.is_symlink() and p.resolve().is_relative_to(root.resolve()),"unsafe path")
    return p

def atomic_json(path,obj):
    with path.open("xb") as f:
        f.write(canonical(obj)+b"\n")

def initialize(root,spec):
    root=Path(root);ident=identity(spec)
    if root.exists():
        require(root.is_dir() and not root.is_symlink(),"unsafe root")
        require(json.loads(path_for(root,"plan.json").read_bytes())==ident,"plan or generator changed")
        return ident
    root.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-plan-",dir=root.parent))
    try:
        atomic_json(stage/"plan.json",ident)
        (stage/"shards").mkdir()
        if root.exists(): raise FileExistsError(root)
        stage.rename(root)
    finally:
        if stage.exists(): shutil.rmtree(stage)
    return ident

def row_bytes(m,d,i):
    row={**m.make(d["family"],d["seed_group"],i),"split":d["split"]}
    require(all(row.get(k) is v for k,v in FLAGS.items()),"unexpected approval")
    payload=row["target"] if m.__name__.endswith(".foundation_geometry") else {"input":row["input"],"target":row["target"]}
    require(row["sample_id"]==digest(canonical(payload)),
            "sample identity mismatch")
    return row,canonical(row)+b"\n"

def input_key(m,row):
    # Foundations condition only on family; repeated conditions are intentional.
    # Their immutable contract deduplicates target programs, not conditions.
    return digest(canonical(row["target"] if m.__name__.endswith(".foundation_geometry") else row["input"]))

def catalog():
    return {"schema":"A7_RECIPE_CATALOG_V1","generators":[
        {"generator":name,"request_schema":module_for(name).REQUEST,
         "families":list(module_for(name).FAMILIES),
         "protocol":("crown_topology_holdout" if name=="staff_edits" else "seed_group_in_domain"),
         "validated":False}
        for name in REGISTRY]}

def sample(spec,split,family,group,index):
    m=checked(spec);q=spec["request"]
    require(split in splits_for(m) and family in families_for(m,split) and type(group) is int
            and group in q[split+"_seeds"] and type(index) is int
            and 0<=index<q["per_family_per_seed"],"sample outside plan")
    row,_=row_bytes(m,{"family":family,"seed_group":group,"split":split},index)
    return {"identity":identity(spec),"row":row,"scope":"single_unaudited_example"}

def receipt(ident,d,n,sha,bytes_written):
    return {"schema":RECEIPT,"plan_sha256":ident["plan_sha256"],
            "package_sha256":ident["package_sha256"],"descriptor":d,
            "count":n,"sha256":sha,"bytes":bytes_written,**FLAGS}

def verify_one(root,ident,m,d,db=None):
    folder=path_for(path_for(root,"shards"),d["id"])
    if not folder.exists():
        raise FileNotFoundError(folder)
    require(folder.is_dir(),"shard is not a directory")
    require({p.name for p in folder.iterdir()}=={"receipt.json","data.jsonl"},"unexpected shard contents")
    meta=json.loads(path_for(folder,"receipt.json").read_bytes())
    h=hashlib.sha256();n=0;length=0
    with path_for(folder,"data.jsonl").open("rb") as f:
        for i in range(d["start"],d["stop"]):
            row,want=row_bytes(m,d,i)
            raw=f.readline(len(want)+1)
            require(raw==want,"shard replay mismatch")
            h.update(raw);n+=1;length+=len(raw)
            if db is not None:
                try:
                    db.execute("INSERT INTO identities VALUES (?,?)",
                               (row["sample_id"],input_key(m,row)))
                except sqlite3.IntegrityError as e:
                    raise ValueError("duplicate sample or input across audited shards") from e
        require(not f.read(1),"extra shard rows")
    actual=receipt(ident,d,n,h.hexdigest(),length)
    require(meta==actual,"receipt mismatch")
    return actual

def generate(root,spec,limit):
    require(type(limit) is int and 1<=limit<=10000,"invalid shard limit")
    root=Path(root);ident=initialize(root,spec);m=checked(spec)
    folder=path_for(root,"shards");created=0;reused=0
    for d in descriptors(spec):
        dest=path_for(folder,d["id"])
        if dest.exists():
            verify_one(root,ident,m,d);reused+=1
            continue
        if created==limit: break
        stage=Path(tempfile.mkdtemp(prefix=".partial-",dir=folder))
        try:
            h=hashlib.sha256();length=0;n=0;seen=set();inputs=set()
            with (stage/"data.jsonl").open("xb") as f:
                for i in range(d["start"],d["stop"]):
                    row,raw=row_bytes(m,d,i);key=row["sample_id"];inp=input_key(m,row)
                    require(key not in seen and inp not in inputs,"duplicate within shard")
                    seen.add(key);inputs.add(inp);f.write(raw);h.update(raw);length+=len(raw);n+=1
            atomic_json(stage/"receipt.json",receipt(ident,d,n,h.hexdigest(),length))
            if dest.exists(): raise FileExistsError(dest)
            stage.rename(dest);created+=1
        finally:
            if stage.exists(): shutil.rmtree(stage)
    return {"created":created,"verified_existing":reused,"plan_sha256":ident["plan_sha256"]}

def audit(root,spec,split=None):
    root=Path(root);ident=identity(spec);m=checked(spec)
    require(root.is_dir() and not root.is_symlink(),"unsafe audit root")
    require(split is None or split in splits_for(m),"invalid split")
    require(json.loads(path_for(root,"plan.json").read_bytes())==ident,"plan or generator changed")
    counts={s:0 for s in splits_for(m) if split is None or s==split};length=0;shards=0
    # Disposable SQLite index, on disk, not an in-memory set of all IDs.
    with tempfile.TemporaryDirectory(prefix=".a7-audit-",dir=root) as tmp:
        db=sqlite3.connect(Path(tmp)/"identities.sqlite")
        try:
            db.execute("PRAGMA cache_size=-4096")
            db.execute("CREATE TABLE identities(sample TEXT PRIMARY KEY,input TEXT UNIQUE)")
            for d in descriptors(spec,split):
                v=verify_one(root,ident,m,d,db)
                db.commit();counts[d["split"]]+=v["count"];length+=v["bytes"];shards+=1
        finally: db.close()
    if split is None:
        # Every expected directory has already been replayed. Counting actual
        # entries detects extras without retaining a million descriptor IDs.
        folder=path_for(root,"shards")
        require(sum(1 for _ in folder.iterdir())==shards,"unexpected entries in shard directory")
    return {"schema":AUDIT,"plan_sha256":ident["plan_sha256"],"package_sha256":ident["package_sha256"],
            "counts":counts,"count":sum(counts.values()),"bytes":length,"shards":shards,
            "cross_split_duplicates_checked":split is None,"scope":"complete_plan" if split is None else split,
            "integrity_splits_read":[s for s,n in counts.items() if n],
            "official_test_accessed":counts.get("test",0)>0,
            "test_evaluated":False,**FLAGS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("catalog","sample","plan","generate","audit"))
    p.add_argument("--request",type=Path)
    p.add_argument("--family")
    p.add_argument("--seed",type=int)
    p.add_argument("--index",type=int)
    p.add_argument("--output",type=Path)
    p.add_argument("--limit",type=int,default=1)
    p.add_argument("--split",choices=(*SPLITS,"test"))
    a=p.parse_args()
    try:
        if a.command=="catalog":
            print(json.dumps(catalog(),sort_keys=True));return
        require(a.request is not None,"request required")
        spec=json.loads(a.request.read_bytes());m=checked(spec)
        if a.command=="sample":
            out=sample(spec,a.split,a.family,a.seed,a.index)
        elif a.command=="plan":
            counts={s:len(spec["request"][s+"_seeds"])*len(families_for(m,s))*spec["request"]["per_family_per_seed"] for s in splits_for(m)}
            out={"identity":identity(spec),"counts":counts,"count":sum(counts.values()),
                 "shards":sum(1 for _ in descriptors(spec))}
        else:
            require(a.output is not None,"output required")
            out=generate(a.output,spec,a.limit) if a.command=="generate" else audit(a.output,spec,a.split)
        print(json.dumps(out,sort_keys=True))
    except (ValueError,OSError,KeyError,TypeError,sqlite3.Error) as e:
        p.exit(2,f"shard operation rejected: {e}\n")

if __name__=="__main__":
    main()
