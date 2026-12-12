"""Explicit shared drawing sessions, independent of training and job queues."""
import json
import hashlib
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from . import drawing_lab, drawing_transform

SCHEMA = "A7_DRAWING_SESSION_V1"
SESSION_ID = re.compile(r"[a-zA-Z0-9_-]{1,48}")


class RevisionConflict(Exception):
    def __init__(self, current):
        self.current = current


class SessionMissing(LookupError):
    pass


def checked_id(value):
    if not isinstance(value, str) or not SESSION_ID.fullmatch(value):
        raise ValueError("invalid session id")
    return value


def db_path(root):
    return Path(root) / "drawing-lab.sqlite3"


def snapshot(ident, revision, scene):
    return {"schema": SCHEMA, "id": ident, "revision": revision, "scene": scene,
            "art_approved": False, "training_approved": False}


def read(root, ident):
    ident = checked_id(ident)
    path = db_path(root)
    if not path.is_file():
        raise SessionMissing(ident)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        try:
            row = db.execute("SELECT revision, scene FROM drawing_sessions WHERE id=?", (ident,)).fetchone()
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc):
                raise SessionMissing(ident) from exc
            raise
    if row is None:
        raise SessionMissing(ident)
    return snapshot(ident, row[0], json.loads(row[1]))


def write(root, data):
    if not isinstance(data, dict) or set(data) != {"id", "expected_revision", "scene"}:
        raise ValueError("expected id, expected_revision and scene")
    ident = checked_id(data["id"])
    expected = data["expected_revision"]
    if type(expected) is not int or not 0 <= expected < 2**63 - 1:
        raise ValueError("invalid expected revision")
    scene = drawing_lab.validate(data["scene"])
    payload = json.dumps(scene, sort_keys=True, separators=(",", ":"), allow_nan=False)
    path = db_path(root)
    if expected and not path.is_file():
        raise RevisionConflict(0)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=5)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS drawing_sessions (id TEXT PRIMARY KEY, revision INTEGER NOT NULL, scene TEXT NOT NULL)")
            row = db.execute("SELECT revision,scene FROM drawing_sessions WHERE id=?", (ident,)).fetchone()
            current = row[0] if row else 0
            if current != expected:
                raise RevisionConflict(current)
            if row:
                _archive(db, ident, current, row[1])
            revision = current + 1
            db.execute("INSERT INTO drawing_sessions(id,revision,scene) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,scene=excluded.scene", (ident,revision,payload))
            _record(db, ident, revision, [{"op":"replace_scene"}], "", payload)
    return snapshot(ident, revision, scene)


def _journal(db):
    db.execute("""CREATE TABLE IF NOT EXISTS drawing_steps (
        id TEXT NOT NULL, revision INTEGER NOT NULL, operations TEXT NOT NULL,
        note TEXT NOT NULL, scene_sha256 TEXT NOT NULL,
        PRIMARY KEY(id, revision))""")


def _record(db, ident, revision, operations, note, payload):
    _journal(db)
    _archive(db, ident, revision, payload)
    db.execute("INSERT INTO drawing_steps VALUES(?,?,?,?,?)",
               (ident, revision, json.dumps(operations, separators=(",", ":"), allow_nan=False),
                note, hashlib.sha256(payload.encode()).hexdigest()))


def _readonly(root):
    path = db_path(root)
    if not path.is_file():
        raise SessionMissing("no drawing sessions")
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def _has_table(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def list_sessions(root):
    if not db_path(root).is_file():
        return {"sessions": []}
    with closing(_readonly(root)) as db:
        if not _has_table(db, "drawing_sessions"):
            return {"sessions": []}
        rows = db.execute("SELECT id, revision FROM drawing_sessions ORDER BY id").fetchall()
    return {"sessions": [{"id": ident, "revision": rev} for ident, rev in rows]}


def summary(root, ident):
    ident = checked_id(ident)
    with closing(_readonly(root)) as db:
        db.execute("BEGIN")
        if not _has_table(db, "drawing_sessions"):
            raise SessionMissing(ident)
        row = db.execute("SELECT revision,scene FROM drawing_sessions WHERE id=?", (ident,)).fetchone()
        if row is None:
            raise SessionMissing(ident)
        rev, raw = row
        scene = json.loads(raw)
        note = None
        if _has_table(db, "drawing_steps"):
            entry = db.execute("SELECT revision,note FROM drawing_steps WHERE id=? AND note!='' ORDER BY revision DESC LIMIT 1", (ident,)).fetchone()
            if entry:
                note = {"revision": entry[0], "text": entry[1], "current": entry[0] == rev}
    return {"schema":"A7_DRAWING_WORKSPACE_SUMMARY_V1", "id":ident, "revision":rev,
            "width":scene["width"], "height":scene["height"],
            "layers":[{**{k:l[k] for k in ("id","kind","fill","opacity","visible")},
                       "has_gradient":l.get("gradient") is not None,
                       "gradient_kind":("radial" if "center" in l["gradient"] else "linear") if l.get("gradient") is not None else None,
                       "has_gradient_alpha":any(s.get("alpha",1)!=1 for s in (l.get("gradient") or {}).get("stops",[])), "has_stroke":l.get("stroke") is not None, "group":l.get("group"), "clips":l.get("clips") or []} for l in scene["layers"]],
            "resume_note":note, "art_approved":False, "training_approved":False}


def get_layer(root, ident, layer_id):
    layer_id = checked_id(layer_id)
    data = read(root, ident)
    for layer in data["scene"]["layers"]:
        if layer["id"] == layer_id:
            return {"id":ident, "revision":data["revision"], "layer":layer}
    raise SessionMissing(layer_id)


def observe(root, ident):
    data = read(root, ident)
    result = drawing_lab.preview({"scene":data["scene"]})
    return {"id":ident, "revision":data["revision"], "image":result["image"],
            "scene_sha256":result["scene_sha256"], "art_approved":False, "training_approved":False}


def steps(root, ident):
    ident = checked_id(ident)
    with closing(_readonly(root)) as db:
        db.execute("BEGIN")
        if not _has_table(db,"drawing_sessions") or not db.execute("SELECT 1 FROM drawing_sessions WHERE id=?", (ident,)).fetchone():
            raise SessionMissing(ident)
        rows = db.execute("SELECT revision,operations,note,scene_sha256 FROM drawing_steps WHERE id=? ORDER BY revision DESC LIMIT 20",(ident,)).fetchall() if _has_table(db,"drawing_steps") else []
    return {"id":ident, "steps":[{"revision":rev,"operations":json.loads(ops),"note":note,"scene_sha256":sha} for rev,ops,note,sha in reversed(rows)],
            "window":20}


def _apply(scene, op):
    if not isinstance(op,dict):
        raise ValueError("invalid drawing operation")
    kind = op.get("op")
    keys = {"add":{"op","layer"}, "update":{"op","id","changes"},
            "remove":{"op","id"}, "move":{"op","id","index"},
            "transform":{"op","target","pivot","translation","rotation_deg","scale"}}
    if not isinstance(kind,str) or kind not in keys or set(op)!=keys[kind]:
        raise ValueError("unknown operation or fields")
    layers = scene["layers"]
    if kind == "transform":
        drawing_transform.apply(scene,op)
    elif kind == "add":
        layers.append(op["layer"])
    else:
        ident = checked_id(op["id"])
        index = next((i for i,l in enumerate(layers) if l["id"]==ident),None)
        if index is None:
            raise ValueError("layer not found")
        if kind == "update":
            changes = op["changes"]
            if not isinstance(changes,dict) or not changes or not set(changes) <= ((set(layers[index])-{"id","kind"}) | drawing_lab.STYLE_FIELDS):
                raise ValueError("invalid layer changes; identity and kind are immutable")
            layers[index] = {**layers[index],**changes}
        elif kind == "remove":
            layers.pop(index)
        else:
            target = op["index"]
            if type(target) is not int or not 0<=target<len(layers):
                raise ValueError("invalid layer index")
            layers.insert(target,layers.pop(index))
    drawing_lab.validate(scene)


def apply_operations(root, data, *, job_id=None):
    if not isinstance(data,dict) or set(data)!={"id","expected_revision","operations","note"}:
        raise ValueError("expected id, expected_revision, operations and note")
    ident = checked_id(data["id"])
    expected, ops, note = data["expected_revision"], data["operations"], data["note"]
    if type(expected) is not int or not 1<=expected<2**63-1:
        raise ValueError("invalid expected revision")
    if not isinstance(note,str) or len(note)>2000 or not isinstance(ops,list) or len(ops)>64 or (not ops and not note.strip()):
        raise ValueError("invalid operations or note")
    request_hash = hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    path = db_path(root)
    if not path.is_file():
        raise SessionMissing(ident)
    with closing(sqlite3.connect(path,timeout=5)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if job_id is not None:
                checked_id(job_id)
                db.execute("CREATE TABLE IF NOT EXISTS drawing_worker_receipts (id TEXT PRIMARY KEY, request_hash TEXT NOT NULL, result TEXT NOT NULL)")
                previous = db.execute("SELECT request_hash,result FROM drawing_worker_receipts WHERE id=?",(job_id,)).fetchone()
                if previous:
                    if previous[0]!=request_hash:
                        raise ValueError("job identity mismatch")
                    return json.loads(previous[1])
            if not _has_table(db,"drawing_sessions"):
                raise SessionMissing(ident)
            row = db.execute("SELECT revision,scene FROM drawing_sessions WHERE id=?", (ident,)).fetchone()
            if row is None:
                raise SessionMissing(ident)
            current, raw = row
            if current != expected:
                raise RevisionConflict(current)
            _archive(db, ident, current, raw)
            scene = json.loads(raw)
            for op in ops:
                _apply(scene,op)
            payload = json.dumps(scene,sort_keys=True,separators=(",",":"),allow_nan=False)
            revision = current + 1
            db.execute("UPDATE drawing_sessions SET revision=?,scene=? WHERE id=?", (revision,payload,ident))
            _record(db,ident,revision,ops,note,payload)
            result = {"id":ident,"revision":revision,"operations_applied":len(ops),
                      "scene_sha256":hashlib.sha256(payload.encode()).hexdigest(),
                      "art_approved":False,"training_approved":False}
            if job_id is not None:
                db.execute("INSERT INTO drawing_worker_receipts VALUES(?,?,?)",
                           (job_id,request_hash,json.dumps(result,sort_keys=True)))
    return result


def _archive(db, ident, revision, raw):
    """Keep immutable scenes; called within the same write transaction."""
    db.execute("""CREATE TABLE IF NOT EXISTS drawing_versions (
        id TEXT NOT NULL, revision INTEGER NOT NULL, scene TEXT NOT NULL,
        scene_sha256 TEXT NOT NULL, PRIMARY KEY(id, revision))""")
    digest = hashlib.sha256(raw.encode()).hexdigest()
    db.execute("INSERT INTO drawing_versions VALUES(?,?,?,?) ON CONFLICT(id,revision) DO NOTHING",
               (ident,revision,raw,digest))
    saved = db.execute("SELECT scene,scene_sha256 FROM drawing_versions WHERE id=? AND revision=?",
                       (ident,revision)).fetchone()
    if saved != (raw,digest):
        raise ValueError("drawing version integrity mismatch")


def _revision(value):
    if type(value) is not int or not 1 <= value < 2**63-1:
        raise ValueError("invalid revision")
    return value


def _load_version(db, ident, revision, current_row):
    if _has_table(db,"drawing_versions"):
        row = db.execute("SELECT scene,scene_sha256 FROM drawing_versions WHERE id=? AND revision=?",
                         (ident,revision)).fetchone()
        if row:
            raw,digest = row
            if hashlib.sha256(raw.encode()).hexdigest() != digest:
                raise ValueError("drawing version integrity mismatch")
            return raw,digest
    # Existing installations have only the current scene until their next write.
    if current_row[0] == revision:
        raw = current_row[1]
        return raw,hashlib.sha256(raw.encode()).hexdigest()
    raise SessionMissing("drawing revision not available")


def versions(root, ident, before=None):
    ident = checked_id(ident)
    if before is not None:
        _revision(before)
    with closing(_readonly(root)) as db:
        db.execute("BEGIN")
        if not _has_table(db,"drawing_sessions"):
            raise SessionMissing(ident)
        current = db.execute("SELECT revision,scene FROM drawing_sessions WHERE id=?", (ident,)).fetchone()
        if current is None:
            raise SessionMissing(ident)
        ceiling = before if before is not None else 2**63-1
        rows = db.execute("SELECT revision,scene_sha256 FROM drawing_versions WHERE id=? AND revision<? ORDER BY revision DESC LIMIT 51",
                          (ident,ceiling)).fetchall() if _has_table(db,"drawing_versions") else []
        entries = dict(rows)
        if current[0] < ceiling:
            entries.setdefault(current[0],hashlib.sha256(current[1].encode()).hexdigest())
        ordered = sorted(entries,reverse=True)
        page = ordered[:50]
        journal = {}
        if page and _has_table(db,"drawing_steps"):
            placeholders = ",".join("?" for _ in page)
            journal = dict(db.execute("SELECT revision,note FROM drawing_steps WHERE id=? AND revision IN ("+placeholders+")",
                                      (ident,*page)).fetchall())
    return {"id":ident,"current_revision":current[0],
            "versions":[{"revision":v,"scene_sha256":entries[v],"note":journal.get(v,"")} for v in page],
            "next_before":page[-1] if len(ordered)>50 else None}


def read_version(root, ident, revision):
    ident = checked_id(ident)
    _revision(revision)
    with closing(_readonly(root)) as db:
        db.execute("BEGIN")
        if not _has_table(db,"drawing_sessions"):
            raise SessionMissing(ident)
        current = db.execute("SELECT revision,scene FROM drawing_sessions WHERE id=?", (ident,)).fetchone()
        if current is None:
            raise SessionMissing(ident)
        raw,digest = _load_version(db,ident,revision,current)
    return {**snapshot(ident,revision,drawing_lab.validate(json.loads(raw))),
            "scene_sha256":digest}


def restore(root, data):
    if not isinstance(data,dict) or set(data)!={"id","expected_revision","source_revision","note"}:
        raise ValueError("expected id, expected_revision, source_revision and note")
    ident = checked_id(data["id"])
    expected = _revision(data["expected_revision"])
    source = _revision(data["source_revision"])
    note = data["note"]
    if not isinstance(note,str) or not note.strip() or len(note)>2000:
        raise ValueError("restore requires a resume note")
    if source >= expected:
        raise ValueError("source revision must precede current revision")
    path = db_path(root)
    if not path.is_file():
        raise SessionMissing(ident)
    with closing(sqlite3.connect(path,timeout=5)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not _has_table(db,"drawing_sessions"):
                raise SessionMissing(ident)
            current = db.execute("SELECT revision,scene FROM drawing_sessions WHERE id=?", (ident,)).fetchone()
            if current is None:
                raise SessionMissing(ident)
            if current[0] != expected:
                raise RevisionConflict(current[0])
            raw,digest = _load_version(db,ident,source,current)
            drawing_lab.validate(json.loads(raw))
            _archive(db,ident,current[0],current[1])
            revision = expected+1
            db.execute("UPDATE drawing_sessions SET revision=?,scene=? WHERE id=?", (revision,raw,ident))
            _record(db,ident,revision,[{"op":"restore","source_revision":source}],note,raw)
    return {"id":ident,"revision":revision,"restored_from":source,"scene_sha256":digest,
            "art_approved":False,"training_approved":False}
