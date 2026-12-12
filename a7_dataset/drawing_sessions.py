"""Explicit shared drawing sessions, independent of training and job queues."""
import json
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
    return snapshot(ident, revision, scene)
