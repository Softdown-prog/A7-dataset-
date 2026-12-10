"""Read-only structural diversity counts; no fit, quality approval or test scoring."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
from .audit import rows,read_small,MAX_ROWS
from .batch import digest,json_bytes,recipe_for

def report(batches):
    groups=defaultdict(lambda:{"count":0,"graphs":Counter(),"geometry":set(),"part_counts":Counter()})
    total=0
    for batch in batches:
        root=Path(batch)
        meta=json.loads(read_small(root/"batch.json"))
        for i,(row,_) in enumerate(rows(root)):
            total+=1
            if total>MAX_ROWS:
                raise ValueError("audit sample limit exceeded")
            r=row["recipe"]
            if r.get("version")!=2 or "parts" not in r:
                raise ValueError("V2 composition required")
            local,expected=recipe_for(meta["seed"],i,meta["size"],meta["profile"],False)
            if row["seed"]!=local or json_bytes(r)!=json_bytes(expected):
                raise ValueError("sample differs from original formula schedule")
            group=groups[(row["family"],r["variant"],row["split"])]
            graph=[[p["id"],p["parent"],p["primitive"]["formula"]] for p in r["parts"]]
            geometry=[{k:p["primitive"][k] for k in ("formula","center","rx","ry","depth","angle")} for p in r["parts"]]
            group["graphs"][json_bytes(graph).decode()]+=1
            group["geometry"].add(digest(json_bytes([graph,geometry])))
            group["part_counts"][len(r["parts"])]+=1
            group["count"]+=1
    if not total:
        raise ValueError("empty composition corpus")
    result=[]
    for (family,variant,split),g in sorted(groups.items()):
        result.append({"family":family,"variant":variant,"split":split,
                       "count":g["count"],"distinct_graphs":len(g["graphs"]),
                       "distinct_geometry":len(g["geometry"]),
                       "part_counts":dict(sorted(g["part_counts"].items())),
                       "graph_frequencies":[{"graph":json.loads(k),"count":n} for k,n in sorted(g["graphs"].items())]})
    return {"schema":"A7_OBJECT_DIVERSITY_V1","total":total,"groups":result,
            "art_approved":False,"training_approved":False}

def main():
    parser=argparse.ArgumentParser(description="Audit structural diversity of original composition batches")
    parser.add_argument("batches",nargs="+")
    args=parser.parse_args()
    try:
        print(json.dumps(report(args.batches),ensure_ascii=False))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    main()
