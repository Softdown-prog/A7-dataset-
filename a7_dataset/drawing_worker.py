"""Persistent, typed Drawing Lab job queue. No shell or model calls."""
import argparse
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from . import drawing_lab as dl, drawing_sessions as ds, drawing_volume, drawing_organic, drawing_chain, drawing_lighting, drawing_material, drawing_wear, drawing_slime, drawing_drip, drawing_water, drawing_smoke, drawing_fire, drawing_sword_trail, drawing_projectile, drawing_orb

SCHEMA="A7_DRAWING_JOB_V1"


class MissingJob(LookupError):
    pass


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)


def path_for(root):
    return Path(root)/"drawing-jobs.sqlite3"


def connect(root, *, write=False):
    path=path_for(root)
    if not write:
        if not path.is_file():
            raise MissingJob()
        return sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=5)
    path.parent.mkdir(parents=True,exist_ok=True)
    return sqlite3.connect(path,timeout=5)


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL,
        status TEXT NOT NULL, created REAL NOT NULL, started REAL, finished REAL,
        attempts INTEGER NOT NULL DEFAULT 0, result TEXT, error TEXT)""")


def validate(data):
    if not isinstance(data,dict) or set(data)!={"id","kind","payload"}:
        raise ValueError("expected job id, kind and payload")
    ds.checked_id(data["id"])
    p=data["payload"]
    kinds={"apply_operations":{"id","expected_revision","operations","note"},
           "render_preview":{"id","revision"},
           "extrude_layer":{"id","expected_revision","layer_id","offset","light","prefix","note"},
           "organic_tube":{"id","expected_revision","recipe","note"},
           "articulated_chain":{"id","expected_revision","recipe","note"},
           "projected_shadow":{"id","expected_revision","recipe","note"},
           "specular_spot":{"id","expected_revision","recipe","note"},
           "material_pass":{"id","expected_revision","recipe","note"},
           "wear_pass":{"id","expected_revision","recipe","note"},
           "slime_static":{"id","expected_revision","recipe","note"},
           "drip_static":{"id","expected_revision","recipe","note"},
           "water_static":{"id","expected_revision","recipe","note"},
           "smoke_static":{"id","expected_revision","recipe","note"},
           "fire_static":{"id","expected_revision","recipe","note"},
           "sword_trail_static":{"id","expected_revision","recipe","note"},
           "projectile_static":{"id","expected_revision","recipe","note"},
           "orb_static":{"id","expected_revision","recipe","note"}}
    kind=data["kind"]
    if not isinstance(kind,str) or kind not in kinds or not isinstance(p,dict) or set(p)!=kinds[kind]:
        raise ValueError("invalid drawing job")
    ds.checked_id(p["id"])
    ds._revision(p.get("revision",p.get("expected_revision")))
    if kind=="apply_operations":
        if not isinstance(p["operations"],list) or len(p["operations"])>64:
            raise ValueError("invalid operation batch")
    if kind=="organic_tube":
        drawing_organic.parameters(p["recipe"])
    if kind=="articulated_chain":
        drawing_chain.recipes(p["recipe"])
    if kind in ("projected_shadow","specular_spot"):
        drawing_lighting.parameters(kind,p["recipe"])
    if kind=="material_pass":
        drawing_material.parameters(p["recipe"])
    if kind=="wear_pass":
        drawing_wear.parameters(p["recipe"])
    if kind=="slime_static":
        drawing_slime.parameters(p["recipe"])
    if kind=="drip_static":
        drawing_drip.parameters(p["recipe"])
    if kind=="water_static":
        drawing_water.parameters(p["recipe"])
    if kind=="smoke_static":
        drawing_smoke.parameters(p["recipe"])
    if kind=="fire_static":
        drawing_fire.parameters(p["recipe"])
    if kind=="sword_trail_static":
        drawing_sword_trail.parameters(p["recipe"])
    if kind=="projectile_static":
        drawing_projectile.parameters(p["recipe"])
    if kind=="orb_static":
        drawing_orb.parameters(p["recipe"])
    if kind=="extrude_layer":
        ds.checked_id(p["layer_id"])
        ds.checked_id(p["prefix"])
        dl.pair(p["offset"])
        dl.pair(p["light"])
    if kind!="render_preview" and (not isinstance(p["note"],str) or len(p["note"])>2000):
        raise ValueError("invalid note")
    return data


def enqueue(root,data):
    data=validate(data)
    ident,kind,payload=data["id"],data["kind"],encoded(data["payload"])
    with closing(connect(root,write=True)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            schema(db)
            old=db.execute("SELECT kind,payload FROM jobs WHERE id=?",(ident,)).fetchone()
            if old and old!=(kind,payload):
                raise ValueError("job id already used with different request")
            if not old:
                db.execute("INSERT INTO jobs(id,kind,payload,status,created) VALUES(?,?,?,'queued',?)",(ident,kind,payload,time.time()))
    return status(root,ident)


def _status(row):
    return dict(zip(("id","kind","status","created","started","finished","attempts","error"),row),schema=SCHEMA)


COLS="id,kind,status,created,started,finished,attempts,error"


def status(root,ident):
    ds.checked_id(ident)
    with closing(connect(root)) as db:
        if not ds._has_table(db,"jobs"):
            raise MissingJob()
        row=db.execute("SELECT "+COLS+" FROM jobs WHERE id=?",(ident,)).fetchone()
    if not row:
        raise MissingJob()
    return _status(row)


def listing(root):
    try:
        with closing(connect(root)) as db:
            rows=db.execute("SELECT "+COLS+" FROM jobs ORDER BY created DESC,id LIMIT 50").fetchall() if ds._has_table(db,"jobs") else []
    except MissingJob:
        rows=[]
    return {"jobs":[_status(row) for row in rows]}


def result(root,ident):
    ds.checked_id(ident)
    with closing(connect(root)) as db:
        if not ds._has_table(db,"jobs"):
            raise MissingJob()
        row=db.execute("SELECT status,result FROM jobs WHERE id=?",(ident,)).fetchone()
    if not row:
        raise MissingJob()
    return {"id":ident,"status":row[0],"result":json.loads(row[1]) if row[1] is not None else None}


def execute(root,ident,kind,p):
    if kind=="apply_operations":
        return ds.apply_operations(root,p,job_id=ident)
    if kind=="render_preview":
        scene=ds.read_version(root,p["id"],p["revision"])["scene"]
        preview=dl.preview({"scene":scene})
        return {"id":p["id"],"revision":p["revision"],**preview}
    if kind in ("extrude_layer","organic_tube","articulated_chain","projected_shadow","specular_spot","material_pass","wear_pass","slime_static","drip_static","water_static","smoke_static","fire_static","sword_trail_static","projectile_static","orb_static"):
        scene=ds.read_version(root,p["id"],p["expected_revision"])["scene"]
        if kind=="extrude_layer":
            ops=drawing_volume.plan(scene,p["layer_id"],p["offset"],p["light"],p["prefix"])
        elif kind=="organic_tube":
            ops=drawing_organic.plan(scene,p["recipe"])
        elif kind=="articulated_chain":
            ops=drawing_chain.plan(scene,p["recipe"])
        elif kind=="material_pass":
            ops=drawing_material.plan(scene,p["recipe"])
        elif kind=="wear_pass":
            ops=drawing_wear.plan(scene,p["recipe"])
        elif kind=="slime_static":
            ops=drawing_slime.plan(scene,p["recipe"])
        elif kind=="drip_static":
            ops=drawing_drip.plan(scene,p["recipe"])
        elif kind=="water_static":
            ops=drawing_water.plan(scene,p["recipe"])
        elif kind=="smoke_static":
            ops=drawing_smoke.plan(scene,p["recipe"])
        elif kind=="fire_static":
            ops=drawing_fire.plan(scene,p["recipe"])
        elif kind=="sword_trail_static":
            ops=drawing_sword_trail.plan(scene,p["recipe"])
        elif kind=="projectile_static":
            ops=drawing_projectile.plan(scene,p["recipe"])
        elif kind=="orb_static":
            ops=drawing_orb.plan(scene,p["recipe"])
        else:
            ops=drawing_lighting.plan(scene,kind,p["recipe"])
        return ds.apply_operations(root,{"id":p["id"],"expected_revision":p["expected_revision"],
                                       "operations":ops,"note":p["note"]},job_id=ident)
    raise ValueError("unsupported job")


def _run_next(root):
    with closing(connect(root,write=True)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            schema(db)
            row=db.execute("SELECT id,kind,payload FROM jobs WHERE status='queued' ORDER BY created,id LIMIT 1").fetchone()
            if row is None:
                return False
            ident,kind,raw=row
            db.execute("UPDATE jobs SET status='running',started=?,attempts=attempts+1 WHERE id=?",(time.time(),ident))
    try:
        value=encoded(execute(root,ident,kind,json.loads(raw)))
        state,error="completed",None
    except Exception as exc:
        value,state,error=None,"failed",type(exc).__name__+": "+str(exc)[:1000]
    with closing(connect(root,write=True)) as db:
        with db:
            db.execute("UPDATE jobs SET status=?,result=?,error=?,finished=? WHERE id=?",(state,value,error,time.time(),ident))
    return True


def serve(root, *, once=False):
    """One Linux supervisor per persistent root; recover interrupted work on restart."""
    import fcntl  # Linux worker; API and queue remain portable.
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    with (root/"drawing-worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with closing(connect(root,write=True)) as db:
            with db:
                schema(db)
                db.execute("UPDATE jobs SET status='queued',started=NULL WHERE status='running'")
        while True:
            worked=_run_next(root)
            if once:
                return worked
            if not worked:
                time.sleep(0.5)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",required=True)
    parser.add_argument("--once",action="store_true")
    args=parser.parse_args()
    serve(args.root,once=args.once)


if __name__=="__main__":
    main()
