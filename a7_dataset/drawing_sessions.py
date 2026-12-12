"""Explicit shared drawing sessions, independent of training and job queues."""
import json
import hashlib
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from . import drawing_lab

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
            row = db.execute("SELECT revision FROM drawing_sessions WHERE id=?", (ident,)).fetchone()
            current = row[0] if row else 0
            if current != expected:
                raise RevisionConflict(current)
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
            "layers":[{k:l[k] for k in ("id","kind","fill","opacity","visible")} for l in scene["layers"]],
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
            "remove":{"op","id"}, "move":{"op","id","index"}}
    if not isinstance(kind,str) or kind not in keys or set(op)!=keys[kind]:
        raise ValueError("unknown operation or fields")
    layers = scene["layers"]
    if kind == "add":
        layers.append(op["layer"])
    else:
        ident = checked_id(op["id"])
        index = next((i for i,l in enumerate(layers) if l["id"]==ident),None)
        if index is None:
            raise ValueError("layer not found")
        if kind == "update":
            changes = op["changes"]
            if not isinstance(changes,dict) or not changes or not set(changes) <= (set(layers[index])-{"id","kind"}):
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


def apply_operations(root, data):
    if not isinstance(data,dict) or set(data)!={"id","expected_revision","operations","note"}:
        raise ValueError("expected id, expected_revision, operations and note")
    ident = checked_id(data["id"])
    expected, ops, note = data["expected_revision"], data["operations"], data["note"]
    if type(expected) is not int or not 1<=expected<2**63-1:
        raise ValueError("invalid expected revision")
    if not isinstance(note,str) or len(note)>2000 or not isinstance(ops,list) or len(ops)>64 or (not ops and not note.strip()):
        raise ValueError("invalid operations or note")
    path = db_path(root)
    if not path.is_file():
        raise SessionMissing(ident)
    with closing(sqlite3.connect(path,timeout=5)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not _has_table(db,"drawing_sessions"):
                raise SessionMissing(ident)
            row = db.execute("SELECT revision,scene FROM drawing_sessions WHERE id=?", (ident,)).fetchone()
            if row is None:
                raise SessionMissing(ident)
            current, raw = row
            if current != expected:
                raise RevisionConflict(current)
            scene = json.loads(raw)
            for op in ops:
                _apply(scene,op)
            payload = json.dumps(scene,sort_keys=True,separators=(",",":"),allow_nan=False)
            revision = current + 1
            db.execute("UPDATE drawing_sessions SET revision=?,scene=? WHERE id=?", (revision,payload,ident))
            _record(db,ident,revision,ops,note,payload)
    return {"id":ident,"revision":revision,"operations_applied":len(ops),
            "scene_sha256":hashlib.sha256(payload.encode()).hexdigest(),
            "art_approved":False,"training_approved":False}
