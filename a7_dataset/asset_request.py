"""Render explicit public original asset recipes, without weights or training."""
import argparse
import base64
import json
from pathlib import Path
import re
import shutil
import tempfile
from . import __version__
from .audit import read_small
from .batch import digest,json_bytes
from .panel import preset,preview,strict_json

SCHEMA="A7_ASSET_REQUEST_V1"
RESULT="A7_ASSET_REQUEST_RESULT_V1"
ID=re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")
SHA=re.compile(r"[a-f0-9]{40}")
TARGETS=("github","vps")

def validate(request):
    required={"schema","id","operation","target","visibility","source","input"}
    if (not isinstance(request,dict) or set(request)!=required or request["schema"]!=SCHEMA
            or not isinstance(request["id"],str) or not ID.fullmatch(request["id"])
            or request["operation"]!="render" or request["target"] not in TARGETS
            or request["visibility"]!="public_synthetic" or request["source"]!="original_procedural"):
        raise ValueError("only explicit public original render requests are supported")
    data=request["input"]
    if not isinstance(data,dict) or set(data) not in ({"preset"},{"recipe"}):
        raise ValueError("choose one preset or explicit recipe")
    if "preset" in data:
        recipe=preset(data["preset"])
    else:
        recipe=data["recipe"]
    if not isinstance(recipe,dict):
        raise ValueError("expected recipe")
    # Reuse the panel validation and analytic renderer. No arbitrary command,
    # URL, model path, external image, or filesystem path accepted.
    if recipe.get("schema")=="A7_ORGANIC_RECIPE_V1":
        raise ValueError("organic recipe not yet supported by public asset request")
    return preview({"recipe":recipe})

def execute(request,output,revision):
    if not isinstance(revision,str) or not SHA.fullmatch(revision):
        raise ValueError("invalid source revision")
    result=validate(request)
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".asset-request-",dir=output.parent))
    assets={}
    def save(name,raw):
        (stage/name).write_bytes(raw)
        assets[name]={"sha256":digest(raw),"bytes":len(raw)}
    def save_json(name,value):
        save(name,json_bytes(value)+b"\n")
    def save_image(name,value):
        raw=base64.b64decode(value["png_base64"],validate=True)
        if digest(raw)!=value["sha256"]:
            raise ValueError("renderer image hash mismatch")
        save(name,raw)
    try:
        save_json("request.json",request)
        save_json("recipe.json",result["recipe"])
        if result["commands"] is not None:
            save_json("commands.json",result["commands"])
        save_image("candidate.png",result["image"])
        for kind,image in result["maps"].items():
            if kind not in ("mask","depth","normal","parts"):
                raise ValueError("unexpected map")
            save_image(kind+".png",image)
        receipt={"schema":RESULT,"id":request["id"],"target":request["target"],
                 "request_sha256":digest(json_bytes(request)),"recipe_sha256":result["recipe_sha256"],
                 "revision":revision,"generator":__version__,"renderer":"dataset-forge-analytic",
                 "status":"review_required","visibility":"public_synthetic","assets":assets,
                 "trained_weights_used":False,"training_approved":False,"art_approved":False,
                 "runtime_promotion":False}
        (stage/"result.json").write_bytes(json_bytes(receipt)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return receipt
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--request",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--revision",required=True)
    a=p.parse_args()
    try:
        r=execute(strict_json(read_small(a.request)),a.output,a.revision)
        print(json.dumps({"id":r["id"],"status":r["status"],"request_sha256":r["request_sha256"]}))
    except (ValueError,OSError,KeyError,TypeError,AttributeError,ArithmeticError) as exc:
        p.exit(2,f"render request rejected: {exc}\n")

if __name__=="__main__":
    main()
