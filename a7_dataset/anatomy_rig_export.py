"""Verify one anatomy split and export local skeleton targets, without reading other splits."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
from .anatomy import FAMILIES,PARENTS,condition
from .anatomy_batch import recipe_for,SCHEMA as BATCH_SCHEMA
from .anatomy_rig import SCHEMA,extract_rig,forward_kinematics
from .audit import read_small,asset
from .batch import digest,json_bytes

SPLITS=("train","validation","test")

def verified_rows(batch,split="train",allow_test=False,verify_assets=False):
    if split not in SPLITS or (split=="test" and not allow_test):
        raise ValueError("test requires explicit final-test authorization")
    root=Path(batch)
    meta=json.loads(read_small(root/"batch.json"))
    count,size,seed=meta["count"],meta["size"],meta["seed"]
    if (meta["schema"]!=BATCH_SCHEMA or meta["evaluation"]!="held_out_proportion_families"
            or type(count) is not int or count<len(FAMILIES)
            or type(size) is not int or not 64<=size<=256 or type(seed) is not int
            or type(meta["recipes_only"]) is not bool
            or meta["part_labels"]!={str(i):role for i,role in enumerate(PARENTS,1)}):
        raise ValueError("invalid anatomy batch")
    expected_indices=(i for i in range(count) if FAMILIES[tuple(FAMILIES)[i%len(FAMILIES)]]==split)
    info=meta["splits"][split]
    checks=sha256()
    seen=set()
    with (root/(split+".jsonl")).open("rb") as stream:
        while line:=stream.readline(65537):
            if len(line)>65536:
                raise ValueError("anatomy record exceeds format budget")
            i=next(expected_indices,None)
            if i is None:
                raise ValueError("unexpected extra anatomy row")
            checks.update(line)
            row=json.loads(line)
            local,r=recipe_for(seed,i,size)
            key=digest(json_bytes(r))
            provenance=row["provenance"]
            if (row["schema"]!="A7_ANATOMY_SAMPLE_V1" or row["split"]!=split
                    or row["sample_id"]!=key or key in seen
                    or json_bytes(row["target"]["recipe"])!=json_bytes(r)
                    or row["input"]["attributes"]!=condition(r)
                    or provenance["source"]!="original_analytic_formula"
                    or provenance["generator"]!=meta["generator"]
                    or provenance["global_seed"]!=seed or provenance["local_seed"]!=local
                    or provenance["index"]!=i):
                raise ValueError("anatomy source identity mismatch")
            expected_assets=set() if meta["recipes_only"] else {"image","mask","depth","normal","parts"}
            if set(row["assets"])!=expected_assets:
                raise ValueError("unexpected anatomy assets")
            if verify_assets:
                for kind,a in row["assets"].items():
                    rel=f"{'images' if kind=='image' else 'maps'}/{key}-{kind}.png"
                    asset(root,a["path"],rel,a["sha256"])
            seen.add(key)
            yield row
    if (next(expected_indices,None) is not None or len(seen)!=info["count"]
            or checks.hexdigest()!=info["sha256"]):
        raise ValueError("anatomy split integrity mismatch")

def export_rigs(batch,output,split="train",allow_test=False,verify_assets=False):
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-rigs-",dir=output.parent))
    try:
        meta=json.loads(read_small(Path(batch)/"batch.json"))
        checks=sha256()
        count=0
        with (stage/"rigs.jsonl").open("wb") as stream:
            for row in verified_rows(batch,split,allow_test,verify_assets):
                rig=extract_rig(row["target"]["recipe"])
                forward_kinematics(rig)
                line=json_bytes({"schema":SCHEMA,"sample_id":row["sample_id"],"split":split,
                                 "input":row["input"],"target":rig})+b"\n"
                stream.write(line)
                checks.update(line)
                count+=1
        if not count:
            raise ValueError("no rig samples")
        report={"schema":SCHEMA,"split":split,"count":count,"source_sha256":meta["splits"][split]["sha256"],
                "rigs_sha256":checks.hexdigest(),"roles":list(PARENTS),"parents":PARENTS,
                "coordinate_system":"normalized_canvas_x_right_y_down_radians",
                "asset_hashes_checked":verify_assets,"training_approved":False,"art_approved":False}
        (stage/"rigs-meta.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    parser=argparse.ArgumentParser(description="Export verified local skeleton targets")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--split",choices=SPLITS,default="train")
    parser.add_argument("--final-test",action="store_true")
    parser.add_argument("--verify-assets",action="store_true")
    a=parser.parse_args()
    try:
        print(json.dumps(export_rigs(a.batch,a.output,a.split,a.final_test,a.verify_assets)))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
