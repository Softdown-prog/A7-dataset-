"""Verify and export exactly one appearance split; no test read by default."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
from .appearance_batch import SCHEMA as BATCH_SCHEMA,SCHEDULE,sample
from .appearance_vector import SCHEMA,contract,normalize,features
from .anatomy import FAMILIES
from .audit import read_small,asset
from .batch import digest,json_bytes
from .maps import encode

def verified_rows(batch,split="train",allow_test=False,verify_assets=False):
    if split not in ("train","validation","test") or (split=="test" and not allow_test):
        raise ValueError("test requires explicit final-test authorization")
    root=Path(batch)
    meta=json.loads(read_small(root/"batch.json"))
    count,size,seed=meta["count"],meta["size"],meta["seed"]
    if (meta["schema"]!=BATCH_SCHEMA or meta["evaluation"]!="held_out_proportion_families"
            or type(count) is not int or count<len(SCHEDULE) or type(size) is not int
            or not 64<=size<=256 or type(seed) is not int or type(meta["recipes_only"]) is not bool):
        raise ValueError("invalid appearance batch")
    indices=(i for i in range(count) if FAMILIES[SCHEDULE[i%len(SCHEDULE)][0]]==split)
    h=sha256()
    seen=set()
    with (root/(split+".jsonl")).open("rb") as stream:
        while line:=stream.readline(131073):
            i=next(indices,None)
            if len(line)>131072 or i is None:
                raise ValueError("unexpected appearance record")
            h.update(line)
            row=json.loads(line)
            expected,maps=sample(seed,i,size)
            expected["provenance"]["generator"]=meta["generator"]
            key=expected["sample_id"]
            if not meta["recipes_only"]:
                for kind,array in maps.items():
                    rel=f"{'images' if kind=='image' else 'maps'}/{key}-{kind}.png"
                    expected["assets"][kind]={"path":rel,"sha256":digest(encode(array))}
            if json_bytes(row)!=json_bytes(expected) or key in seen:
                raise ValueError("appearance source identity mismatch")
            if verify_assets:
                for a in expected["assets"].values():
                    asset(root,a["path"],a["path"],a["sha256"])
            seen.add(key)
            yield row
    if (next(indices,None) is not None or len(seen)!=meta["splits"][split]["count"]
            or h.hexdigest()!=meta["splits"][split]["sha256"]):
        raise ValueError("appearance split integrity mismatch")

def export_vectors(batch,output,split="train",allow_test=False,verify_assets=False):
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-appearance-vectors-",dir=output.parent))
    try:
        h=sha256()
        n=0
        with (stage/"vectors.jsonl").open("wb") as stream:
            for row in verified_rows(batch,split,allow_test,verify_assets):
                target=row["target"]
                v,c,mask=normalize(target["outfit"],target["rig"])
                attrs=row["input"]["attributes"]
                line=json_bytes({"schema":SCHEMA,"sample_id":row["sample_id"],"split":split,
                                 "input":attrs,"features":features(attrs).tolist(),
                                 "rig":target["rig"],"target":{"values":v.tolist(),"categories":c.tolist(),
                                 "active_mask":mask.tolist()}})+b"\n"
                h.update(line)
                stream.write(line)
                n+=1
        meta=json.loads(read_small(Path(batch)/"batch.json"))
        report={"schema":SCHEMA,"contract":contract(),"split":split,"count":n,
                "source_sha256":meta["splits"][split]["sha256"],"vectors_sha256":h.hexdigest(),
                "assets_checked":verify_assets,"training_approved":False,"art_approved":False}
        (stage/"vectors-meta.json").write_bytes(json_bytes(report)+b"\n")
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
    p.add_argument("--split",choices=("train","validation","test"),default="train")
    p.add_argument("--final-test",action="store_true")
    p.add_argument("--verify-assets",action="store_true")
    a=p.parse_args()
    try:
        print(json.dumps(export_vectors(a.batch,a.output,a.split,a.final_test,a.verify_assets)))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        p.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
