"""Persistent local queue. Explicit workers, no daemon, no automatic retries."""
import argparse
from contextlib import closing, contextmanager
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import time

from . import __version__
from . import manager
from .batch import json_bytes

SCHEMA="A7_LOCAL_JOB_V1"
PARAMS={
    "generate": {"name","kind","profile","seed","size","count","train_count",
                 "validation_count","test_count","recipes_only","materials"},
    "train": {"dataset","run","epochs","batch_size","seed","threads"},
}
TERMINAL=("completed","failed","cancelled","interrupted")

def validate_request(request):
    if not isinstance(request,dict) or set(request)!={"operation","parameters"}:
        raise ValueError("invalid job request")
    op,p=request["operation"],request["parameters"]
    if op not in PARAMS or not isinstance(p,dict) or not set(p)<=PARAMS[op]:
        raise ValueError("invalid job parameters")
    required={"name","kind"} if op=="generate" else {"dataset","run"}
    if not required<=set(p):
        raise ValueError("missing job parameters")
    for k in required-{"kind"}:
        manager.identifier(p[k])
    if op=="generate" and (p["kind"] not in manager.PROFILES or
            p.get("profile",manager.PROFILES[p["kind"]][0]) not in manager.PROFILES[p["kind"]]):
        raise ValueError("unknown generator profile")
    for k in ("seed","size","count","train_count","validation_count","test_count","epochs","batch_size","threads"):
        if k in p and p[k] is not None and type(p[k]) is not int:
            raise ValueError("expected integer: "+k)
    for k in ("recipes_only","materials"):
        if k in p and type(p[k]) is not bool:
            raise ValueError("expected boolean: "+k)
    # Semantic counts/ranges are enforced again by the authoritative manager.
    json_bytes(request)
    return request

def queue_path(root):
    p=Path(root).resolve()/"jobs"
    if p.is_symlink():
        raise ValueError("queue directory must not be symlink")
    return p

@contextmanager
def connect(root,write=False):
    p=queue_path(root)
    db=p/"queue.sqlite3"
    if db.is_symlink():
        raise ValueError("queue database must not be symlink")
    if write:
        p.mkdir(parents=True,exist_ok=True)
        connection=sqlite3.connect(db,isolation_level=None)
    else:
        if not db.exists():
            yield None
            return
        connection=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,isolation_level=None)
    with closing(connection) as c:
        c.row_factory=sqlite3.Row
        if write:
            c.execute("""CREATE TABLE IF NOT EXISTS jobs (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                id TEXT NOT NULL UNIQUE, request TEXT NOT NULL,
                status TEXT NOT NULL, created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL, enqueued_version TEXT NOT NULL,
                worker_version TEXT, started_at TEXT, finished_at TEXT,
                phase TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0,
                total INTEGER, error TEXT, result TEXT
            )""")
        yield c

def decode(row):
    if row is None:
        return None
    value=dict(row)
    value["schema"]=SCHEMA
    value["request"]=json.loads(value["request"])
    if value["result"] is not None:
        value["result"]=json.loads(value["result"])
    return value

def get(root,job):
    manager.identifier(job)
    with connect(root) as c:
        row=None if c is None else c.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
    if row is None:
        raise ValueError("unknown job")
    return decode(row)

def list_jobs(root):
    with connect(root) as c:
        return [] if c is None else [decode(r) for r in c.execute("SELECT * FROM jobs ORDER BY seq")]

def enqueue(root,job,request):
    manager.identifier(job)
    request=validate_request(request)
    now=manager.timestamp()
    with connect(root,True) as c:
        try:
            c.execute("INSERT INTO jobs(id,request,status,created_at,updated_at,enqueued_version,phase) VALUES(?,?,?,?,?,?,?)",
                      (job,json_bytes(request).decode(),"queued",now,now,__version__,"queued"))
        except sqlite3.IntegrityError as exc:
            raise ValueError("job ID already exists") from exc
    return get(root,job)

@contextmanager
def worker_lock(root,job):
    # Advisory per-job lock, released by Linux when process exits or is killed.
    # Never unlink the lock file: that would allow two workers to lock different inodes.
    path=queue_path(root)/(manager.identifier(job)+".lock")
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("job worker is active") from exc
        yield
    finally:
        os.close(fd)

def cancel(root,job):
    manager.identifier(job)
    now=manager.timestamp()
    with connect(root,True) as c:
        cursor=c.execute("UPDATE jobs SET status='cancelled',phase='cancelled',updated_at=?,finished_at=? WHERE id=? AND status='queued'",(now,now,job))
        if cursor.rowcount!=1:
            raise ValueError("only queued jobs can be cancelled")
    return get(root,job)

def recover(root,job):
    if get(root,job)["status"]!="running":
        raise ValueError("only interrupted running jobs can be recovered")
    with worker_lock(root,job):
        now=manager.timestamp()
        with connect(root,True) as c:
            cursor=c.execute("UPDATE jobs SET status='interrupted',phase='interrupted',updated_at=?,finished_at=?,error=? WHERE id=? AND status='running'",
                             (now,now,"Worker lock released before final receipt; inspect catalog before submitting a new job.",job))
            if cursor.rowcount!=1:
                raise ValueError("job no longer running")
    return get(root,job)

def run_next(root):
    # Claim under a short SQLite transaction. Independent explicit workers
    # can process different jobs; no global resource or parallelism quota.
    with connect(root,True) as c:
        row=c.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY seq LIMIT 1").fetchone()
    if row is None:
        return None
    job=row["id"]
    with worker_lock(root,job):
        now=manager.timestamp()
        with connect(root,True) as c:
            cursor=c.execute("UPDATE jobs SET status='running',phase='starting',worker_version=?,started_at=?,updated_at=? WHERE id=? AND status='queued'",
                             (__version__,now,now,job))
            if cursor.rowcount!=1:
                return None
        last_phase=None
        last_write=0.
        def progress(phase,done,total):
            nonlocal last_phase,last_write
            tick=time.monotonic()
            if phase==last_phase and done!=total and tick-last_write<1:
                return
            with connect(root,True) as c:
                c.execute("UPDATE jobs SET phase=?,done=?,total=?,updated_at=? WHERE id=? AND status='running'",
                          (phase,done,total,manager.timestamp(),job))
            last_phase,last_write=phase,tick
        try:
            request=validate_request(get(root,job)["request"])
            op=request["operation"]
            func=manager.generate_dataset if op=="generate" else manager.train_dataset
            record=func(root,**request["parameters"],progress=progress)
            result={"id":record["id"],"kind":record["kind"],
                    "catalog":("datasets" if op=="generate" else "runs")}
            now=manager.timestamp()
            with connect(root,True) as c:
                c.execute("UPDATE jobs SET status='completed',phase='completed',done=1,total=1,updated_at=?,finished_at=?,result=? WHERE id=? AND status='running'",
                          (now,now,json_bytes(result).decode(),job))
        except (Exception,KeyboardInterrupt) as exc:
            now=manager.timestamp()
            status="interrupted" if isinstance(exc,KeyboardInterrupt) else "failed"
            with connect(root,True) as c:
                c.execute("UPDATE jobs SET status=?,phase=?,updated_at=?,finished_at=?,error=? WHERE id=? AND status='running'",
                          (status,status,now,now,type(exc).__name__+": "+str(exc),job))
        return get(root,job)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    sub=p.add_subparsers(dest="command",required=True)
    add=sub.add_parser("enqueue")
    add.add_argument("--job",required=True)
    add.add_argument("--request",required=True,help="Local JSON request")
    for cmd in ("show","cancel","recover"):
        sub.add_parser(cmd).add_argument("--job",required=True)
    sub.add_parser("list")
    sub.add_parser("run-next")
    a=p.parse_args()
    try:
        if a.command=="enqueue":
            result=enqueue(a.root,a.job,json.loads(manager.read_small(Path(a.request))))
        elif a.command=="list":
            result=list_jobs(a.root)
        elif a.command=="run-next":
            result=run_next(a.root)
        elif a.command=="show":
            result=get(a.root,a.job)
        elif a.command=="cancel":
            result=cancel(a.root,a.job)
        else:
            result=recover(a.root,a.job)
        print(json.dumps(result,ensure_ascii=False,allow_nan=False))
        if a.command=="run-next" and result and result["status"]!="completed":
            return 1
        return 0
    except (ValueError,OSError,KeyError,TypeError,sqlite3.Error) as exc:
        p.exit(2,f"error: {exc}\n")

if __name__=="__main__":
    raise SystemExit(main())
