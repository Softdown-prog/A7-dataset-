import base64
import json
import unittest
from unittest.mock import patch

from a7_dataset import evidence_publish as pub


def sha(n):
    return f"{n:040x}"


class FakeGitHub:
    def __init__(self, hidden=True, collide=False):
        self.hidden = hidden
        self.collide = collide
        self.head = sha(1)
        self.blobs = {}
        self.trees = {sha(2): {}}
        self.commits = {self.head: sha(2)}
        self.requests = []
        self.counter = 100

    def allocate(self):
        self.counter += 1
        return sha(self.counter)

    def request(self, method, suffix, payload=None, *, accept=(200,)):
        self.requests.append((method, suffix, payload))
        if suffix == "":
            return 200, {"full_name": pub.REPOSITORY, "private": self.hidden,
                         "visibility": "private" if self.hidden else "public",
                         "archived": False, "default_branch": "main"}
        if suffix == "/git/ref/heads/main":
            return 200, {"object": {"sha": self.head}}
        if suffix.startswith("/contents/"):
            path, ref = suffix[len("/contents/"):].split("?ref=")
            oid = self.trees[self.commits[ref]].get(path)
            if oid is None:
                self.assert_acceptable(404, accept)
                return 404, {}
            raw = self.blobs[oid]
            return 200, {"type": "file", "sha": oid, "size": len(raw), "encoding": "base64",
                         "content": base64.b64encode(raw).decode("ascii")}
        if suffix.startswith("/git/commits/"):
            return 200, {"tree": {"sha": self.commits[suffix.rsplit("/", 1)[-1]]}}
        if suffix == "/git/blobs":
            raw = base64.b64decode(payload["content"], validate=True)
            oid = pub.blob_id(raw)
            self.blobs[oid] = raw
            return 201, {"sha": oid}
        if suffix == "/git/trees":
            oid = self.allocate()
            tree = dict(self.trees[payload["base_tree"]])
            tree.update({e["path"]: e["sha"] for e in payload["tree"]})
            self.trees[oid] = tree
            return 201, {"sha": oid}
        if suffix == "/git/commits":
            if payload["parents"] != [self.head]:
                raise AssertionError("stale base")
            oid = self.allocate()
            self.commits[oid] = payload["tree"]
            return 201, {"sha": oid}
        if suffix == "/git/refs/heads/main":
            if payload["force"] is not False:
                raise AssertionError("forced publication")
            if self.collide:
                self.collide = False
                current = dict(self.trees[self.commits[self.head]])
                foreign = b"manual private index remains independent"
                blob = pub.blob_id(foreign)
                self.blobs[blob] = foreign
                current["index.json"] = blob
                tree = self.allocate()
                self.trees[tree] = current
                self.head = self.allocate()
                self.commits[self.head] = tree
                self.assert_acceptable(422, accept)
                return 422, {}
            self.head = payload["sha"]
            return 200, {"object": {"sha": self.head}}
        raise AssertionError(suffix)

    @staticmethod
    def assert_acceptable(status, expected):
        if status not in expected:
            raise AssertionError(status)


class PrivateEvidenceTests(unittest.TestCase):
    time = "2026-12-10T12:00:00+00:00"
    files = {"index.json": b'{"fixture":true}\n', "preview-0.png": b"mock verified PNG bytes"}

    def test_never_mutates_public_destination_or_bad_paths(self):
        api = FakeGitHub(hidden=False)
        with self.assertRaises(pub.PublicationError):
            pub.publish(api, "first", self.time, self.files)
        self.assertEqual([r[0] for r in api.requests], ["GET"])
        api = FakeGitHub()
        for bad in ({"index.json": b"{}", "../weights.npz": b"no"},
                    {"index.json": b"{}", "weights.npz": b"no"}):
            with self.assertRaises(pub.PublicationError):
                pub.publish(api, "first", self.time, bad)
        with self.assertRaises(ValueError):
            pub.publish(api, "../escape", self.time, self.files)
        self.assertEqual(api.requests, [])

    def test_atomic_concurrent_publication_and_immutable_replay(self):
        api = FakeGitHub(collide=True)
        self.assertEqual(pub.publish(api, "second", self.time, self.files), "published_verified")
        count = len([r for r in api.requests if r[0] == "PATCH"])
        self.assertEqual(count, 2)
        self.assertIn("index.json", api.trees[api.commits[api.head]])
        self.assertEqual(pub.publish(api, "second", self.time, self.files), "unchanged")
        self.assertEqual(len([r for r in api.requests if r[0] == "PATCH"]), count)
        with self.assertRaises(pub.PublicationError):
            pub.publish(api, "second", self.time, {"index.json": b"changed"})
        self.assertEqual(pub.publish(api, "older", "2026-12-09T12:00:00+00:00",
                                     {"index.json": b"older"}), "published_verified")
        latest = pub.read_index(api, api.head)
        self.assertEqual(latest["latest"], "second")
        self.assertEqual(sorted(latest["runs"]), ["older", "second"])

    def test_dry_run_default_never_connects(self):
        with patch("sys.argv", ["evidence_publish", "--root", "/unused", "--checkpoint", "first"]), \
                patch.object(pub, "bundle", return_value=("first", self.time, self.files)), \
                patch.object(pub, "GitHub") as github, patch("builtins.print") as report:
            pub.main()
        github.assert_not_called()
        self.assertEqual(json.loads(report.call_args.args[0])["status"], "dry_run_no_network")


if __name__ == "__main__":
    unittest.main()
