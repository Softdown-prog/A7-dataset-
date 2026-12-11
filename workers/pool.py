"""Run independent, typed development jobs concurrently with durable receipts."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
import multiprocessing
import os
from pathlib import Path
import re
import time
from . import tasks

SCHEMA="A7_DEV_WORKER_PLAN_V1"
RECEIPT="A7_DEV_WORKER_RECEIPT_V1"
SUMMARY="A7_DEV_WORKER_RUN_V1"

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def hash_file(p):
    h=sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def identifier(s):
    if not isinstance(s,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}",s):
        raise ValueError("invalid worker ID")
    return s

def validate(plan):
    tasks.require(isinstance(plan,dict) and set(plan)=={"schema","jobs"} and plan["schema"]==SCHEMA,
                  "invalid worker plan")
    jobs=plan["jobs"]
    tasks.require(isinstance(jobs,list) and jobs,"empty plan")
    ids=set()
    for job in jobs:
        tasks.require(isinstance(job,dict) and set(job)=={"id","task","params"},"invalid job")
        key=identifier(job["id"])
        tasks.require(key not in ids,"duplicate worker ID")
        ids.add(key)
        tasks.validate(job["task"],job["params"])
    canonical(plan)
    return plan

def atomic(path,value):
    temp=path.with_suffix(".tmp")
    with temp.open("x",encoding="utf-8") as f:
        f.write(canonical(value).decode()+"\n"); f.flush(); os.fsync(f.fileno())
    os.replace(temp,path)

def assets(out):
    items=[]
    for p in sorted(out.rglob("*")):
        if p.is_symlink():
            raise ValueError("worker output symlink")
        if p.is_file() and p.name!="receipt.json":
            items.append({"path":p.relative_to(out).as_posix(),"bytes":p.stat().st_size,
                          "sha256":hash_file(p)})
    return items

def run_job(job,out):
    start=time.monotonic()
    result=None; error=None
    try:
        result=tasks.execute(job["task"],job["params"],out)
        status="completed"
    except Exception as exc:
        status="failed";error=type(exc).__name__+": "+str(exc)
    receipt={"schema":RECEIPT,"id":job["id"],"task":job["task"],
             "status":status,"result":result,"error":error,
             "pid":os.getpid(),"seconds":round(time.monotonic()-start,6),
             "assets":assets(out)}
    atomic(out/"receipt.json",receipt)
    return receipt

def run(plan,output,workers=None):
    plan=validate(plan)
    if workers is None:
        workers=min(len(plan["jobs"]),os.cpu_count() or 1)
    tasks.require(type(workers) is int and workers>0,"invalid pool size")
    root=Path(output)
    # A run directory is immutable evidence: never overwrite a prior run.
    root.mkdir(parents=True,exist_ok=False)
    atomic(root/"plan.json",plan)
    state={"schema":SUMMARY,"status":"running","workers_requested":workers,
           "plan_sha256":hash_file(root/"plan.json"),"jobs":{
               j["id"]:{"task":j["task"],"status":"queued"} for j in plan["jobs"]},
           "training_started":False,"runtime_promotion":False}
    atomic(root/"summary.json",state)
    for job in plan["jobs"]:
        (root/job["id"]).mkdir()
    with ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context("spawn")) as pool:
        futures={pool.submit(run_job,j,root/j["id"]):j for j in plan["jobs"]}
        for future in as_completed(futures):
            j=futures[future]; key=j["id"]
            try:
                receipt=future.result()
                state["jobs"][key]={"task":j["task"],"status":receipt["status"],
                    "seconds":receipt["seconds"],"receipt":key+"/receipt.json",
                    "receipt_sha256":hash_file(root/key/"receipt.json"),
                    "result":receipt["result"],"error":receipt["error"]}
            except Exception as exc:
                state["jobs"][key]={"task":j["task"],"status":"failed",
                                    "error":type(exc).__name__+": "+str(exc)}
            atomic(root/"summary.json",state)
            print(json.dumps({"worker":key,"status":state["jobs"][key]["status"]}),flush=True)
    state["status"]="completed" if all(j["status"]=="completed" for j in state["jobs"].values()) else "failed"
    atomic(root/"summary.json",state)
    return state

def status(root,verify=False):
    root=Path(root).resolve()
    state=json.loads((root/"summary.json").read_bytes())
    tasks.require(state["schema"]==SUMMARY,"invalid worker summary")
    if verify:
        tasks.require(hash_file(root/"plan.json")==state["plan_sha256"],"plan hash mismatch")
        for key,job in state["jobs"].items():
            identifier(key)
            if "receipt" not in job:
                tasks.require(job["status"]!="completed","missing receipt")
                continue
            path=root/key/"receipt.json"
            tasks.require(not path.is_symlink() and not (root/key).is_symlink()
                          and hash_file(path)==job["receipt_sha256"],"receipt hash mismatch")
            receipt=json.loads(path.read_bytes())
            tasks.require(receipt["schema"]==RECEIPT and receipt["id"]==key
                          and receipt["status"]==job["status"] and assets(root/key)==receipt["assets"],
                          "worker payload mismatch")
    return state

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("list")
    r=sub.add_parser("run");r.add_argument("--plan",type=Path,required=True)
    r.add_argument("--output",required=True);r.add_argument("--workers",type=int)
    s=sub.add_parser("status");s.add_argument("--output",required=True);s.add_argument("--verify",action="store_true")
    a=p.parse_args()
    try:
        if a.cmd=="list":
            print(json.dumps(tasks.CATALOG,indent=2));return
        value=run(json.loads(a.plan.read_bytes()),a.output,a.workers) if a.cmd=="run" else status(a.output,a.verify)
        print(json.dumps(value,indent=2))
        if a.cmd=="run" and value["status"]!="completed":
            raise SystemExit(1)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        p.exit(2,f"worker pool rejected: {exc}\n")

if __name__=="__main__":
    main()
