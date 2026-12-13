"""Compose deterministic effect frames with a shared static vector base."""
import argparse
import base64
from copy import deepcopy
import json
from pathlib import Path
import shutil
import tempfile

from .. import drawing_effect_animation as temporal
from ..batch import digest, json_bytes
from . import effect_composition as bridge, effect_emission as emission
from . import effect_occlusion as occlusion, scene

SCHEMA = "A7_GRAPHICS_EFFECT_ANIMATION_V1"
RESULT = "A7_GRAPHICS_EFFECT_ANIMATION_FRAME_V1"
SEQUENCE = "A7_GRAPHICS_EFFECT_ANIMATION_SEQUENCE_V1"
BATCH = "A7_GRAPHICS_EFFECT_ANIMATION_BATCH_V1"
MAX_BATCH = 4
MAX_BATCH_BYTES = 24 * 1024 * 1024
SHARED = ("base","occluder_coverage")
CHANNELS = ("base","base_relit","effects","effect_emissive","composite",
            "effect_coverage","composite_coverage","occluder_coverage",
            "visible_effect_coverage","visible_effect_emissive")


def capabilities():
    return {"schema":SCHEMA,"resultSchema":RESULT,"sequenceSchema":SEQUENCE,
            "available":bridge.capabilities()["available"],
            "families":list(temporal.OPERATORS),"frameRange":[4,32],"sizeRange":[32,512],
            "baseMotion":False,"sharedBase":True,"channels":list(CHANNELS),
            "previewEndpoint":"/api/v1/graphics-effect-animation-preview",
            "exampleEndpoint":"/api/v1/graphics-effect-animation-example",
            "batchEndpoint":"/api/v1/graphics-effect-animation-batch",
            "batchSchema":BATCH,"maxBatchFrames":MAX_BATCH,"maxBatchBytes":MAX_BATCH_BYTES,
            "export":"cli","atlas":{"schema":"A7_GRAPHICS_EFFECT_ATLAS_V1",
                                     "export":"cli_from_sequence","maxPageEdge":4096},
            "persistent":False,"training":False}


def frame_request(clip,index):
    """Construct an ordinary V3 request from an animation frame."""
    t=temporal.frame_time(clip["effect"],index)
    effects,recipe=temporal.scene_at(clip["effect"],t)
    request={"schema":occlusion.SCHEMA,
             "composition":{"schema":emission.SCHEMA,"base":clip["base"],
                            "effects":effects,"placement":clip["placement"],
                            "emission":clip["emission"]},
             "part_placement":clip["part_placement"]}
    occlusion.validate(request)
    return request,recipe


def validate(clip):
    scene.fields(clip,("schema","base","effect","placement","emission","part_placement"))
    scene.require(clip["schema"]==SCHEMA,"invalid composite animation schema")
    effect=temporal.validate(clip["effect"])
    # Validate every sampled scene before starting an expensive base render.
    # Stable IDs also keep emission declarations and clip references meaningful.
    expected=None
    for index in range(effect["frame_count"]):
        request,_=frame_request(clip,index)
        ids=tuple(layer["id"] for layer in request["composition"]["effects"]["layers"])
        scene.require(expected is None or expected==ids,"effect layer topology changed")
        expected=ids
    return clip


class Prepared:
    """One base render per sequence, no process-global cache."""
    def __init__(self,clip):
        self.clip=deepcopy(validate(clip))
        self.clip_hash=digest(json_bytes(self.clip))
        self.base=bridge.render_base(self.clip["base"])

    def frame(self,index):
        request,recipe=frame_request(self.clip,index)
        report,maps=occlusion.build_prepared(request,self.base)
        scene.require(set(maps)==set(report["channels"])==set(CHANNELS),
                      "unexpected composition channels")
        for key,raw in maps.items():
            channel=report["channels"][key]
            scene.require(channel["sha256"]==digest(raw) and channel["bytes"]==len(raw),
                          "composition channel receipt mismatch: "+key)
        effect=self.clip["effect"]
        result={"schema":RESULT,**bridge.FLAGS,"clip_sha256":self.clip_hash,
                "frame":index,"time":temporal.frame_time(effect,index),
                "time_ms":index*effect["frame_duration_ms"],"size":report["size"],
                "composition":report,"effect_recipe":recipe}
        return result,request,maps


def preview(data):
    scene.fields(data,("clip","frame"))
    # Reject out-of-range indices before constructing the renderer.
    temporal.validate(data["clip"]["effect"])
    temporal.frame_time(data["clip"]["effect"],data["frame"])
    prepared=Prepared(data["clip"])
    report,request,maps=prepared.frame(data["frame"])
    return {"manifest":report,"recipe":request,
            "images":{k:{**report["composition"]["channels"][k],
                         "png_base64":base64.b64encode(raw).decode("ascii")}
                      for k,raw in maps.items()}}


def batch_preview(data):
    """Bounded, stateless batch; reuse the base once within this request."""
    scene.fields(data,("clip","start","count"))
    scene.require(isinstance(data["clip"],dict),"invalid clip")
    effect=temporal.validate(data["clip"].get("effect"))
    start,count=data["start"],data["count"]
    scene.require(type(start) is int and type(count) is int and
                  0<=start<effect["frame_count"] and 1<=count<=MAX_BATCH and
                  start+count<=effect["frame_count"],"invalid preview batch range")
    prepared=Prepared(data["clip"])
    result={"schema":BATCH,**bridge.FLAGS,"clip_sha256":prepared.clip_hash,
            "start":start,"count":count,"frame_count":effect["frame_count"],
            "frame_duration_ms":effect["frame_duration_ms"],"loop":effect["loop"],"frames":[]}
    used=len(json_bytes(result))
    for index in range(start,start+count):
        report,request,maps=prepared.frame(index)
        entry={"manifest":report,"recipe":request,
               "images":{k:{**report["composition"]["channels"][k],
                            "png_base64":base64.b64encode(raw).decode("ascii")}
                         for k,raw in maps.items()}}
        used+=len(json_bytes(entry))+1
        scene.require(used<=MAX_BATCH_BYTES,"preview batch exceeds byte budget; use fewer frames or CLI")
        result["frames"].append(entry)
    return result


def export(clip,output):
    """Stream one frame at a time; store invariant channels only once."""
    output=Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    prepared=Prepared(clip)
    effect=prepared.clip["effect"]
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-composite-effect-",dir=output.parent))
    try:
        def write(name,raw):
            path=stage/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(raw)
            return {"path":name,"bytes":len(raw),"sha256":digest(raw)}
        source=write("clip.json",json_bytes(prepared.clip))
        base_report,base_manifest,native,_,_,_=prepared.base
        base_files={key:write("base_maps/"+key+".png",raw) for key,raw in sorted(native.items())}
        base_files["manifest"]=write("base_maps/manifest.json",json_bytes(base_manifest))
        base_files["report"]=write("base_maps/report.json",json_bytes(base_report))
        result={"schema":SEQUENCE,**bridge.FLAGS,"clip":source,
                "family":effect["family"],"size":[effect["width"],effect["height"]],
                "origin":"top_left","frame_count":effect["frame_count"],
                "frame_duration_ms":effect["frame_duration_ms"],"loop":effect["loop"],
                "duration_ms":effect["frame_count"]*effect["frame_duration_ms"],
                "base_maps_scope":"static_base_only","base_maps":base_files,
                "shared":{},"frames":[]}
        for index in range(effect["frame_count"]):
            report,request,maps=prepared.frame(index)
            folder=f"frame-{index:02d}/"
            files={}
            for key in CHANNELS:
                raw=maps[key]
                if key in SHARED:
                    if key not in result["shared"]:
                        result["shared"][key]=write("shared/"+key+".png",raw)
                    meta=result["shared"][key]
                    scene.require(meta["bytes"]==len(raw) and meta["sha256"]==digest(raw),
                                  "static channel changed: "+key)
                    files[key]=meta
                else:
                    files[key]=write(folder+key+".png",raw)
            result["frames"].append({"frame":index,"time":report["time"],"time_ms":report["time_ms"],
                        "request":write(folder+"request.json",json_bytes(request)),
                        "manifest":write(folder+"manifest.json",json_bytes(report)),
                        "images":files})
        write("sequence.json",json_bytes(result))
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        stage.rename(output)
        return result
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def example(family="fire"):
    clip=temporal.example(family)
    # Reuse the lighting study's static shield and material settings.
    study=emission.example()
    declarations={}
    if family=="fire":
        declarations={k:v for k,v in study["emission"].items() if k.startswith("flame_")}
    elif family=="orb":
        declarations={k:v for k,v in study["emission"].items() if k.startswith("orb_")}
        for spec in declarations.values():
            if spec["light"] is not None:
                spec["light"]["position"]=[.5,.5,1.2]
    return {"schema":SCHEMA,"base":study["base"],"effect":clip,
            "placement":"front","emission":declarations,
            "part_placement":{"gem_left":"behind","gem_right":"behind","rune":"behind"}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--clip",type=Path)
    source.add_argument("--family",choices=tuple(temporal.OPERATORS))
    args=parser.parse_args()
    clip=json.loads(args.clip.read_text(encoding="utf-8")) if args.clip else example(args.family)
    print(json.dumps(export(clip,args.output),indent=2))


if __name__=="__main__":
    main()
