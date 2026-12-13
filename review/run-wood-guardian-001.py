"""Test-only orchestration. No graphics algorithms or engine modifications."""
import base64
import hashlib
import json
import os
import time
from pathlib import Path

from a7_dataset import drawing_sessions as ds, drawing_worker as worker

out=Path("out/wood-guardian")
out.mkdir(parents=True,exist_ok=False)
root=out/"workspace"
plan=json.loads(Path("review/wood-guardian-001.json").read_text())
receipts=[]
started=time.monotonic()
ds.write(root,{"id":plan["id"],"expected_revision":0,"scene":plan["scene"]})
def save_json(name,value):
    (out/name).write_text(json.dumps(value,indent=2,allow_nan=False))
try:
    for job in plan["jobs"]:
        worker.enqueue(root,job)
        worker.serve(root,once=True)
        status=worker.status(root,job["id"])
        result=worker.result(root,job["id"])
        receipts.append({"job":job["id"],"kind":job["kind"],"status":status,"result":None if job["kind"]=="render_preview" else result["result"]})
        save_json("receipts.json",receipts)
        if status["status"]!="completed":
            raise RuntimeError(f'{job["id"]}: {status["error"]}')
        if job["kind"]=="render_preview":
            value=result["result"]
            raw=base64.b64decode(value["image"]["png_base64"],validate=True)
            if hashlib.sha256(raw).hexdigest()!=value["image"]["sha256"]:
                raise ValueError("PNG receipt hash mismatch")
            (out/(job["id"]+".png")).write_bytes(raw)
            (out/(job["id"]+".ts")).write_text(value["typescript"])
            save_json(job["id"]+".json",value["scene"])
            save_json(job["id"]+"-receipt.json",{"image_sha256":value["image"]["sha256"],"scene_sha256":value["scene_sha256"],"art_approved":value["art_approved"],"training_approved":value["training_approved"],"revision":value["revision"]})
finally:
    snapshot=ds.read(root,plan["id"])
    save_json("summary.json",{"source_revision":plan["base_revision"],"run_revision":os.environ.get("GITHUB_SHA"),"last_revision":snapshot["revision"],"layers":len(snapshot["scene"]["layers"]),"groups":sorted({l["group"] for l in snapshot["scene"]["layers"] if l.get("group")}),"jobs_attempted":len(receipts),"jobs_completed":sum(r["status"]["status"]=="completed" for r in receipts),"elapsed_seconds":round(time.monotonic()-started,3),"art_approved":False,"training_approved":False})
    print((out/"summary.json").read_text())
