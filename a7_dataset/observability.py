"""Read an existing Dataset Forge catalog and export verified review evidence."""
import argparse
import base64
import io
import json
import math
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import shutil
import tempfile

from PIL import Image

from . import job_queue, manager

SCHEMA = "A7_NEURAL_OBSERVATION_V1"
MAX_PNG = 8 * 1024 * 1024
HEX = re.compile(r"[0-9a-f]{64}")
PNG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}\.png")
METADATA = ("schema", "hidden", "parameters", "torch", "input_dim",
            "output_dim", "raster_evaluated")
METRICS = ("training_loss", "training_seconds", "process_metrics", "neural",
           "retrieval_baseline", "nearest_baseline", "mean_nearest_baseline",
           "style_mean_baseline", "train_samples", "validation_samples")
FILTERS = {"checkpoint", "kind", "version", "since"}
KINDS = frozenset(manager.TRAINERS)


def hash_bytes(blob):
    return sha256(blob).hexdigest()


def selected(values, keys):
    return {key: values[key] for key in keys if key in values}


def instant(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("timezone required")
    return dt.astimezone(timezone.utc)


def files(root, checkpoint):
    where = manager.directory(root, "runs", checkpoint)
    run = manager.read_json(where / "run.json")
    if (run.get("schema") != manager.RUN_SCHEMA or run.get("id") != checkpoint
            or run.get("kind") not in KINDS or run.get("status") != "completed"
            or run.get("model_path") != "model" or run.get("test_evaluated") is not False):
        raise ValueError("invalid managed run")
    model = where / "model"
    if model.is_symlink() or not model.is_dir():
        raise ValueError("invalid model directory")
    report_path = model / "report.json"
    report = manager.read_json(report_path)
    weights = model / "weights.npz"
    if (manager.hash_file(report_path) != run.get("report_sha256")
            or manager.hash_file(weights) != run.get("weights_sha256")
            or report.get("weights_sha256") != run.get("weights_sha256")
            or report.get("schema") != manager.TRAINERS[run["kind"]][1]
            or report.get("source_sha256") != run.get("source_sha256")):
        raise ValueError("checkpoint integrity mismatch")
    dp, dataset, _ = manager.load_dataset(root, run["dataset_id"])
    if (manager.hash_file(dp / "dataset.json") != run.get("dataset_record_sha256")
            or dataset["kind"] != run["kind"]
            or run["source_sha256"] != {k: dataset["splits"][k]["sha256"]
                                       for k in ("train", "validation")}):
        raise ValueError("dataset provenance mismatch")
    return run, report, dataset, model, weights.stat().st_size


def metadata(r, p, size):
    return {**selected(r, ("id", "dataset_id", "kind", "trainer_version", "completed_at",
                           "report_sha256", "weights_sha256", "dataset_record_sha256",
                           "source_sha256", "test_evaluated")),
            "architecture": selected(p, METADATA), "weights_bytes": size,
            "code_revision": r.get("code_revision") if re.fullmatch(
                r"[0-9a-f]{40}", str(r.get("code_revision", ""))) else None}


def numeric_data(v):
    # Do not publish free-form error reasons, paths or arbitrary strings.
    if type(v) in (bool, int) or v is None:
        return v
    if type(v) is float:
        if math.isfinite(v):
            return v
        raise ValueError("non-finite metric")
    if isinstance(v, list):
        return [numeric_data(x) for x in v]
    if isinstance(v, dict):
        return {k: numeric_data(x) for k, x in v.items()
                if re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,63}", k) and k != "failure_reasons"}
    return None


def raster(model, pred):
    name, checksum = pred.get("image"), pred.get("image_sha256")
    if not isinstance(name, str) or not PNG.fullmatch(name) or not HEX.fullmatch(str(checksum)):
        raise ValueError("preview not recorded in manifest")
    # Current trainers place preview PNGs beside report.json.
    path = model / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing verified preview")
    with path.open("rb") as stream:
        raw = stream.read(MAX_PNG + 1)
    if len(raw) > MAX_PNG or hash_bytes(raw) != checksum:
        raise ValueError("preview integrity mismatch")
    with Image.open(io.BytesIO(raw)) as image:
        if image.format != "PNG" or image.width * image.height > 4_194_304:
            raise ValueError("invalid preview raster")
        image.verify()
    return raw, checksum


def history(root, args):
    out, invalid = [], []
    for r in manager.catalog(root)["runs"]:
        if any(args.get(k) is not None and args[k] != r.get(attr)
               for k, attr in (("checkpoint", "id"), ("kind", "kind"), ("version", "trainer_version"))):
            continue
        try:
            date = instant(r["completed_at"])
            if args.get("since") and date < instant(args["since"]):
                continue
            run, report, _, _, size = files(root, r["id"])
            out.append((date, metadata(run, report, size)))
        except (ValueError, OSError, KeyError, TypeError):
            invalid.append(r["id"])
    return {"checkpoints": [record for _, record in sorted(out, key=lambda e: (e[0], e[1]["id"]), reverse=True)],
            "unverified_checkpoints": sorted(invalid)}


def query(root, tool, **args):
    allowed = {
        "list_models": FILTERS, "get_training_history": FILTERS,
        "get_latest_training_report": FILTERS,
        "get_model_metadata": {"checkpoint"}, "get_training_metrics": {"checkpoint"},
        "get_render_preview": {"checkpoint", "index"},
        "compare_checkpoints": {"checkpoint", "other"},
        "get_dataset_statistics": {"dataset"},
        "get_training_status": set(), "get_backup_status": {"checkpoint"},
        "get_system_resources": {"checkpoint"},
    }
    if tool not in allowed or set(args) - allowed[tool]:
        raise ValueError("unknown query or argument")
    if args.get("since"):
        instant(args["since"])
    if args.get("kind") and args["kind"] not in KINDS:
        raise ValueError("unknown model kind")
    if tool in ("list_models", "get_training_history"):
        return history(root, args)
    if tool == "get_dataset_statistics":
        _, ds, _ = manager.load_dataset(root, manager.identifier(args.get("dataset")))
        splits = {k: selected(v, ("count", "samples", "families", "categories", "sha256"))
                  for k, v in ds["splits"].items()}
        return {**selected(ds, ("id", "kind", "profile", "generator", "metadata_sha256")), "splits": splits}
    if tool == "get_training_status":
        with job_queue.connect(root) as db:
            if db is None:
                return {"status": "unavailable", "jobs": []}
            rows = db.execute("SELECT id,request,status,phase,done,total,started_at,updated_at "
                              "FROM jobs WHERE status IN ('queued','running') ORDER BY seq").fetchall()
        return {"status": "queue_observed", "jobs": [
            selected(dict(r), ("id", "status", "phase", "done", "total", "started_at", "updated_at"))
            for r in rows if json.loads(r["request"]).get("operation") == "train"]}
    if tool == "get_latest_training_report":
        rows = history(root, args)["checkpoints"]
        if not rows:
            return {"status": "unavailable", "reason": "no verified checkpoint matched"}
        args = {"checkpoint": rows[0]["id"]}
    checkpoint = manager.identifier(args.get("checkpoint"))
    run, report, ds, model, size = files(root, checkpoint)
    md = metadata(run, report, size)
    metrics = numeric_data(selected(report, METRICS))
    if tool == "get_model_metadata":
        return md
    if tool == "get_training_metrics":
        return {"checkpoint": checkpoint, "metrics": metrics}
    if tool == "get_latest_training_report":
        return {"model": md, "metrics": metrics}
    if tool == "get_backup_status":
        return {"checkpoint": checkpoint, "status": "unverified",
                "reason": "no R2 verification receipt is connected"}
    if tool == "get_system_resources":
        return {"checkpoint": checkpoint, "training_process": metrics.get("process_metrics"),
                "live_vps_status": "unavailable", "disk": None}
    if tool == "get_render_preview":
        i = args.get("index", 0)
        preds = report.get("predictions", [])
        if type(i) is not int or i < 0 or i >= len(preds):
            raise ValueError("invalid preview index")
        pred = preds[i]
        if "image" not in pred:
            return {"checkpoint": checkpoint, "status": "unavailable", "reason": "no PNG recorded"}
        raw, checksum = raster(model, pred)
        return {"checkpoint": checkpoint, "index": i, "sha256": checksum, "mime": "image/png",
                "base64": base64.b64encode(raw).decode("ascii")}
    other = manager.identifier(args.get("other"))
    b, bp, _, _, _ = files(root, other)
    fields = ("kind", "trainer", "trainer_version", "source_sha256")
    if (any(run[k] != b[k] for k in fields) or report.keys() != bp.keys()
            or run["dataset_record_sha256"] != b["dataset_record_sha256"]):
        return {"comparable": False, "reason": "different trainer or dataset protocol"}
    return {"comparable": True, "checkpoint": checkpoint, "other": other,
            "metrics": metrics, "other_metrics": numeric_data(selected(bp, METRICS))}


def export(root, checkpoint, destination):
    """Atomic local review bundle. Does not perform any network operation."""
    run, report, _, model, size = files(root, checkpoint)
    dest = Path(destination)
    if dest.exists() or dest.is_symlink():
        raise ValueError("destination already exists")
    stage = Path(tempfile.mkdtemp(prefix=".observability-", dir=dest.parent))
    try:
        entries = []
        for i, pred in enumerate(report.get("predictions", [])[:6]):
            if "image" not in pred:
                continue
            raw, checksum = raster(model, pred)
            name = f"preview-{i}.png"
            (stage / name).write_bytes(raw)
            entries.append({"file": name, "sha256": checksum})
        metadata_value = metadata(run, report, size)
        output = {"schema": SCHEMA, "model": metadata_value, "previews": entries,
                  "metrics": numeric_data(selected(report, METRICS)),
                  "backup": {"status": "unverified"},
                  "promotion_approved": False}
        manager.write_json(stage / "index.json", output)
        manager.publish(stage, dest)
        return output
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    read = sub.add_parser("query")
    read.add_argument("tool")
    read.add_argument("--args", default="{}")
    ex = sub.add_parser("export")
    ex.add_argument("--checkpoint", required=True)
    ex.add_argument("--output", required=True)
    a = parser.parse_args()
    try:
        result = (query(a.root, a.tool, **json.loads(a.args)) if a.action == "query" else
                  export(a.root, a.checkpoint, a.output))
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        # Do not return host paths from filesystem errors to a caller.
        parser.exit(2, f"observability unavailable ({type(exc).__name__})\n")


if __name__ == "__main__":
    main()
