"""Export object graph targets without reading other splits."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
from .audit import read_small
from .baseline import corpus_rows
from .batch import digest,json_bytes
from .object_vector import SCHEMA,contract,normalize_object,reconstruct_object

def export_graphs(corpus,output,split="train",allow_test=False):
    if split not in ("train","validation","test") or (split=="test" and not allow_test):
        raise ValueError("test requires explicit final-test authorization")
    root,output=Path(corpus),Path(output)
    if output.exists():
        raise FileExistsError(output)
    meta=json.loads(read_small(root/"corpus.json"))
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-graphs-",dir=output.parent))
    count=skipped=0
    checks=sha256()
    try:
        raw=json_bytes(contract())+b"\n"
        (stage/"contract.json").write_bytes(raw)
        with (stage/"graphs.jsonl").open("wb") as stream:
            for row in corpus_rows(root,split):
                recipe=row["target"]["recipe"]
                if recipe.get("version")!=2 or "parts" not in recipe:
                    skipped+=1
                    continue
                target=normalize_object(recipe)
                reconstruct_object(row["input"]["attributes"],target)
                line=json_bytes({"schema":SCHEMA,"sample_id":row["sample_id"],"split":split,
                                 "input":row["input"],"target":target})+b"\n"
                stream.write(line)
                checks.update(line)
                count+=1
        if not count:
            raise ValueError("no V2 compositions")
        report={"schema":SCHEMA,"split":split,"count":count,"skipped":skipped,
                "source_sha256":meta["splits"][split]["sha256"],"graphs_sha256":checks.hexdigest(),
                "contract_sha256":digest(raw),"evaluation":meta["evaluation"],
                "training_approved":False,"art_approved":False}
        (stage/"graphs-meta.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    parser=argparse.ArgumentParser(description="Export V2 composition supervision")
    parser.add_argument("--corpus",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--split",choices=("train","validation","test"),default="train")
    parser.add_argument("--final-test",action="store_true")
    args=parser.parse_args()
    try:
        print(json.dumps(export_graphs(args.corpus,args.output,args.split,args.final_test)))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
