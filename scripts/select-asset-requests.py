"""Select only newly added immutable request files from a main push."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from a7_dataset.asset_request import ID,SHA,TARGETS,validate
from a7_dataset.audit import read_small
from a7_dataset.batch import json_bytes
from a7_dataset.panel import strict_json

def select(before,after,output):
    if not SHA.fullmatch(before) or not SHA.fullmatch(after) or before=="0"*40:
        raise ValueError("expected actual before/after commit identities")
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=after:
        raise ValueError("checkout does not match event")
    subprocess.run(["git","merge-base","--is-ancestor",before,after],check=True)
    raw=subprocess.check_output(["git","diff","--name-status","-z","--no-renames",before,after,"--","asset_requests/"])
    fields=raw.decode("utf-8").split("\0")[:-1]
    if len(fields)%2:
        raise ValueError("unexpected diff")
    requests=[]
    for status,name in zip(fields[::2],fields[1::2]):
        p=Path(name)
        if p.suffix!=".json":
            continue
        if status!="A" or p.parent!=Path("asset_requests") or not ID.fullmatch(p.stem):
            raise ValueError("request IDs are immutable; add a new top-level JSON file")
        if p.is_symlink() or not p.is_file():
            raise ValueError("invalid request file")
        data=strict_json(read_small(p))
        if data.get("id")!=p.stem:
            raise ValueError("filename must match request id")
        # Full contract/raster validation runs on GitHub-hosted runner first.
        validate(data)
        requests.append(data)
    output=Path(output)
    output.mkdir(parents=True,exist_ok=False)
    counts={t:0 for t in TARGETS}
    for t in TARGETS:
        (output/t).mkdir()
    for data in requests:
        t=data["target"]
        (output/t/(data["id"]+".json")).write_bytes(json_bytes(data)+b"\n")
        counts[t]+=1
    return counts

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--before",required=True)
    p.add_argument("--after",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    counts=select(a.before,a.after,a.output)
    print(json.dumps(counts))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"],"a") as out:
            for t,n in counts.items():
                out.write(f"{t}={str(n>0).lower()}\n")

if __name__=="__main__":
    main()
