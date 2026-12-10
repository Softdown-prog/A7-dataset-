"""Explicit, opt-in publication of verified A7 observations to a private GitHub index."""
import argparse
import base64
from datetime import datetime, timezone
from hashlib import sha1, sha256
import http.client
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import quote

from . import manager, observability

REPOSITORY = "Softdown-prog/A7-training-evidence"
API_ROOT = "/repos/" + REPOSITORY
PREFIX = "managed/v1"
INDEX_PATH = PREFIX + "/index.json"
SCHEMA = "A7_PRIVATE_MANAGED_EVIDENCE_V1"
TOKEN_VARIABLE = "A7_EVIDENCE_GITHUB_TOKEN"
MAX_RESPONSE = 10 * 1024 * 1024
MAX_INDEX = 512 * 1024
MAX_RUNS = 500
GIT_SHA = re.compile(r"[0-9a-f]{40}")


class PublicationError(RuntimeError):
    """Safe diagnostic: never embeds remote response, credentials or report bytes."""


def git_sha(value):
    if not isinstance(value, str) or not GIT_SHA.fullmatch(value):
        raise PublicationError("Invalid Git object identity")
    return value


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8") + b"\n"


def get_sha(blob):
    return sha256(blob).hexdigest()


class GitHub:
    def __init__(self, token):
        if not token or any(c.isspace() for c in token):
            raise PublicationError("Missing or invalid scoped publication token")
        self.token = token

    def request(self, method, suffix, payload=None, *, accept=(200,)):
        # No configurable host, no redirects, no token in arguments or logs.
        connection = http.client.HTTPSConnection("api.github.com", timeout=30)
        try:
            connection.request(method, API_ROOT + suffix,
                               body=None if payload is None else json_bytes(payload),
                               headers={"Authorization": "Bearer " + self.token,
                                        "Accept": "application/vnd.github+json",
                                        "Content-Type": "application/json",
                                        "X-GitHub-Api-Version": "2022-11-28",
                                        "User-Agent": "A7-verified-evidence"})
            response = connection.getresponse()
            status = response.status
            if status not in accept:
                raise PublicationError(f"GitHub rejected an evidence operation: HTTP {status}")
            if status in (404, 409, 422):
                return status, {}
            data = response.read(MAX_RESPONSE + 1)
            if len(data) > MAX_RESPONSE:
                raise PublicationError("Oversized GitHub response")
            result = json.loads(data)
            if not isinstance(result, dict):
                raise PublicationError("Unexpected GitHub response")
            return status, result
        finally:
            connection.close()


def check_private(api):
    _, repo = api.request("GET", "")
    if (repo.get("full_name") != REPOSITORY or repo.get("private") is not True
            or repo.get("visibility") != "private" or repo.get("archived") is not False
            or repo.get("default_branch") != "main"):
        raise PublicationError("Destination is not the expected active private repository")
    permissions = repo.get("permissions")
    if isinstance(permissions, dict) and permissions.get("push") is False:
        raise PublicationError("Publication identity lacks destination write access")
    return repo


def bundle(root, checkpoint, compare_to=None):
    checkpoint = manager.identifier(checkpoint)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "review"
        receipt = observability.export(root, checkpoint, stage)
        if receipt["model"].get("id") != checkpoint:
            raise PublicationError("Checkpoint export identity mismatch")
        if compare_to is not None:
            receipt["comparison"] = observability.query(root, "compare_checkpoints",
                                                        checkpoint=checkpoint, other=compare_to)
        files = {"index.json": json_bytes(receipt)}
        for p in receipt["previews"]:
            name = p["file"]
            if not re.fullmatch(r"preview-[0-5]\.png", name) or name in files:
                raise PublicationError("Invalid preview identifier")
            preview = stage / name
            if preview.is_symlink() or not preview.is_file():
                raise PublicationError("Invalid preview file")
            raw = preview.read_bytes()
            if len(raw) > observability.MAX_PNG or get_sha(raw) != p["sha256"]:
                raise PublicationError("Preview differs from verified export")
            files[name] = raw
        return checkpoint, receipt["model"]["completed_at"], files


def read_index(api, head):
    code, data = api.request("GET", "/contents/" + INDEX_PATH + "?ref=" + head,
                             accept=(200, 404))
    if code == 404:
        return {"schema": SCHEMA, "latest": None, "runs": {}}
    if data.get("encoding") != "base64" or type(data.get("size")) is not int \
            or not 1 <= data["size"] <= MAX_INDEX or not isinstance(data.get("content"), str):
        raise PublicationError("Invalid managed index response")
    raw = base64.b64decode("".join(data["content"].split()), validate=True)
    if len(raw) != data["size"]:
        raise PublicationError("Invalid managed index size")
    index = json.loads(raw)
    if not isinstance(index, dict) or set(index) != {"schema", "latest", "runs"} \
            or index.get("schema") != SCHEMA or not isinstance(index.get("runs"), dict):
        raise PublicationError("Unknown managed index")
    if (len(index["runs"]) > MAX_RUNS or
            (index["latest"] is not None and index["latest"] not in index["runs"])):
        raise PublicationError("Invalid managed index entries")
    return index


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise PublicationError("Checkpoint timestamp lacks timezone")
    return dt.astimezone(timezone.utc)


def read_file(api, head, path):
    code, data = api.request("GET", "/contents/" + quote(path, safe="/") + "?ref=" + head,
                             accept=(200, 404))
    if code == 404 or data.get("type") != "file":
        raise PublicationError("Expected remote evidence is missing")
    return data


def blob_id(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                usedforsecurity=False).hexdigest()


def publish(api, checkpoint, finished, files):
    # This is not a general Git publisher. It accepts only an in-memory bundle
    # produced by bundle(); no input paths are accepted at the network boundary.
    checkpoint = manager.identifier(checkpoint)
    finished_time = timestamp(finished)
    if ("index.json" not in files or len(files) > 7 or
            any(f != "index.json" and not re.fullmatch(r"preview-[0-5]\.png", f)
                for f in files)):
        raise PublicationError("Unexpected bundle assets")
    path = PREFIX + "/runs/" + checkpoint
    entry = {"path": path + "/index.json", "completed_at": finished,
             "files_sha256": {f: get_sha(raw) for f, raw in sorted(files.items())}}
    for _ in range(4):
        check_private(api)
        _, ref = api.request("GET", "/git/ref/heads/main")
        head = git_sha(ref["object"]["sha"])
        index = read_index(api, head)
        prior = index["runs"].get(checkpoint)
        if prior is not None:
            if prior != entry:
                raise PublicationError("Checkpoint already exists with different evidence")
            for name, raw in files.items():
                actual = read_file(api, head, path + "/" + name)
                if actual.get("sha") != blob_id(raw) or actual.get("size") != len(raw):
                    raise PublicationError("Remote evidence file differs from index")
            return "unchanged"
        if len(index["runs"]) >= MAX_RUNS:
            raise PublicationError("Managed index needs a new namespace or archival")
        _, parent = api.request("GET", "/git/commits/" + head)
        parent_tree = git_sha(parent["tree"]["sha"])
        # Never overwrite unindexed files (manual repair/foreign writer).
        for name in files:
            existing, _ = api.request("GET", "/contents/" + quote(path + "/" + name, safe="/")
                                      + "?ref=" + head, accept=(200, 404))
            if existing != 404:
                raise PublicationError("Destination has unindexed checkpoint content")
        latest = index["latest"]
        if latest is None or (finished_time, checkpoint) > (
                timestamp(index["runs"][latest]["completed_at"]), latest):
            index["latest"] = checkpoint
        index["runs"][checkpoint] = entry
        index_bytes = json_bytes(index)
        if len(index_bytes) > MAX_INDEX:
            raise PublicationError("Managed index exceeds its supported size")
        content = {path + "/" + name: raw for name, raw in files.items()}
        content[INDEX_PATH] = index_bytes
        items = []
        for filename, raw in sorted(content.items()):
            _, blob = api.request("POST", "/git/blobs",
                                  {"content": base64.b64encode(raw).decode("ascii"),
                                   "encoding": "base64"}, accept=(201,))
            if git_sha(blob["sha"]) != blob_id(raw):
                raise PublicationError("GitHub returned an unexpected blob identity")
            items.append({"path": filename, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        _, tree = api.request("POST", "/git/trees", {"base_tree": parent_tree, "tree": items},
                              accept=(201,))
        _, commit = api.request("POST", "/git/commits",
                                {"message": "Publish verified A7 checkpoint evidence",
                                 "tree": git_sha(tree["sha"]), "parents": [head]}, accept=(201,))
        new = git_sha(commit["sha"])
        check_private(api)
        status, _ = api.request("PATCH", "/git/refs/heads/main",
                                {"sha": new, "force": False}, accept=(200, 409, 422))
        # A concurrent writer causes a non-fast-forward rejection; reread and
        # rebuild on its new head. No force-push or loss of its latest index.
        if status == 200:
            observed = read_index(api, new)
            if observed["runs"].get(checkpoint) != entry:
                raise PublicationError("External index verification failed")
            for name, raw in files.items():
                actual = read_file(api, new, path + "/" + name)
                if actual.get("sha") != blob_id(raw) or actual.get("size") != len(raw):
                    raise PublicationError("External evidence verification failed")
            return "published_verified"
    raise PublicationError("Concurrent update or branch rules blocked evidence publication")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--compare-to")
    parser.add_argument("--publish", action="store_true",
                        help="Allow GitHub writes; without this flag, no network is used.")
    a = parser.parse_args()
    try:
        checkpoint, finished, files = bundle(a.root, a.checkpoint, a.compare_to)
        status = (publish(GitHub(os.environ.get(TOKEN_VARIABLE)), checkpoint, finished, files)
                  if a.publish else "dry_run_no_network")
        print(json.dumps({"status": status, "files_verified": len(files)}))
    except (ValueError, OSError, TypeError, KeyError, PublicationError,
            http.client.HTTPException) as exc:
        # Never echo server error payloads, local paths, reports or token.
        safe = str(exc) if isinstance(exc, PublicationError) else type(exc).__name__
        parser.exit(2, f"evidence publication not confirmed: {safe}\n")


if __name__ == "__main__":
    main()
