"""Stream aligned volumetric passes across one validated four-view animation.

Two pose traversals: establish one depth interval, then rasterize each frame.
No full-clip geometry or raster atlas is retained in memory.
"""
import argparse
import base64
import json
import math
from pathlib import Path
import shutil
import tempfile

from ..batch import digest, json_bytes
from . import volumetric as volume
from .volume_animation import clip_frames, validate_clip
from .volume_materials import settings, ShadowMap
from .volume_masks import groups as mask_groups
from .volume_rig_spec import compile_rig
from .volume_render_passes import _interval, build_posed

SCHEMA = "A7_VOLUME_ANIMATION_PASSES_V1"


def capabilities():
    return {"schema": SCHEMA, "endpoint": "/api/v1/volume-animation-passes-preview",
            "sizeRange": [32, volume.MAX_FRAME_SIZE], "frameCountRange": [4,32],
            "directions": list(volume.DIRECTIONS), "supersample": 1,
            "preview": "one_frame_one_direction", "export": "cli_frame_sequence",
            "atlas": {"schema":"A7_VOLUME_PASS_ATLAS_V1","export":"cli_from_frame_sequence",
                      "maxPageEdge":4096,"nativePixels":True},
            "bundle":{"schema":"A7_VOLUME_ANIMATION_BUNDLE_V1",
                      "export":"cli_from_atlas","verify":"cli_no_extraction","streaming":True},
            "persistent": False, "training": False}


class PreparedClip:
    def __init__(self, recipe, clip, size, depth_range=None, mask_spec=None):
        if not isinstance(recipe,dict) or not isinstance(clip,dict):
            raise ValueError("expected recipe and clip objects")
        if type(size) is not int or not 32 <= size <= volume.MAX_FRAME_SIZE:
            raise ValueError("invalid size")
        if "rig" not in recipe:
            raise ValueError("animation passes require an explicit rig")
        self.recipe, self.clip, self.size = recipe, clip, size
        self.triangles = volume.mesh(recipe)
        self.rig = compile_rig(recipe["rig"], {part for part,_,_ in self.triangles})
        validate_clip(clip,self.rig)
        self.mask_spec = mask_spec
        self.groups = mask_groups(recipe,mask_spec) if mask_spec is not None else {}
        self.interval, self.source = self._shared_interval(depth_range)

    def poses(self):
        return clip_frames(self.triangles,self.rig,self.clip)

    def _shared_interval(self, requested):
        radius = 1e-6
        result = None
        target = self.recipe["camera"]["target"]
        count = 0
        for posed in self.poses():
            count += 1
            if not posed:
                raise ValueError("empty posed mesh")
            if requested is not None:
                result,_ = _interval(self.recipe,posed,requested)
            else:
                for _,_,vertices in posed:
                    for vertex in vertices:
                        distance = math.dist(vertex,target)
                        if not math.isfinite(distance):
                            raise ValueError("nonfinite posed depth")
                        radius = max(radius,distance)
        if count != self.clip["frameCount"]:
            raise ValueError("unexpected animation frame count")
        if requested is not None:
            return result,"explicit_shared_interval"
        return [-radius,radius],"clip_sampled_mesh_bounding_sphere"

    def render(self, posed, index, direction, shadow_map=None):
        manifest,payloads = build_posed(self.recipe,posed,direction,self.size,
                                        self.interval,self.source,self.groups,
                                        mask_spec=self.mask_spec,shadow_map=shadow_map,
                                        frame=index,clip=self.clip)
        if manifest["alpha_bbox"] is None:
            raise ValueError("empty animation frame")
        row = list(volume.DIRECTIONS).index(direction)
        manifest["atlas_rect"] = [index*self.size,row*self.size,self.size,self.size]
        return manifest,payloads


def preview(data):
    required = {"recipe","clip","direction","frame"}
    optional = {"size","depth_range","mask_spec"}
    if (not isinstance(data,dict) or not required <= data.keys()
            or data.keys()-required-optional):
        raise ValueError("expected recipe, clip, direction, frame and optional size, depth_range, mask_spec")
    if any(key in data and data[key] is None for key in optional):
        raise ValueError("omit optional fields rather than null")
    direction,index = data["direction"],data["frame"]
    if not isinstance(direction,str) or direction not in volume.DIRECTIONS or type(index) is not int:
        raise ValueError("invalid direction or frame")
    clip = data["clip"]
    if (not isinstance(clip,dict) or type(clip.get("frameCount")) is not int
            or not 0 <= index < clip["frameCount"]):
        raise ValueError("frame outside clip")
    prepared = PreparedClip(data["recipe"],clip,data.get("size",96),
                            data.get("depth_range"),data.get("mask_spec"))
    for at,posed in enumerate(prepared.poses()):
        if at == index:
            manifest,payloads = prepared.render(posed,index,direction)
            return {"manifest":manifest,"recipe":data["recipe"],"clip":clip,
                    "images":{key:{"png_base64":base64.b64encode(raw).decode("ascii")}
                              for key,raw in payloads.items()}}
    raise ValueError("frame outside clip")


def export(recipe, clip, output, size=96, *, depth_range=None, mask_spec=None):
    """Publish a new directory only after all frame PNGs and receipts are written."""
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    prepared = PreparedClip(recipe,clip,size,depth_range,mask_spec)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".a7-animation-passes-",dir=output.parent))
    try:
        inputs = {"recipe.json":json_bytes(recipe),"clip.json":json_bytes(clip),
                  "request.json":json_bytes({"size":size,"depth_range":prepared.interval})}
        if mask_spec is not None:
            inputs["mask_spec.json"] = json_bytes(mask_spec)
        for name,raw in inputs.items():
            (stage/name).write_bytes(raw)
        result = {"schema":SCHEMA,"status":"review_required",
                  "art_approved":False,"training_approved":False,"runtime_promotion":False,
                  "input_sha256":{name:digest(raw) for name,raw in inputs.items()},
                  "clip_id":clip["id"],"frame_count":clip["frameCount"],
                  "frame_duration_ms":clip["frameDurationMs"],"loop":clip["loop"],
                  "size":[size,size],"row_order":list(volume.DIRECTIONS),
                  "atlas_size":[size*clip["frameCount"],size*len(volume.DIRECTIONS)],
                  "atlas_layout_only":True,"camera":recipe["camera"],
                  "depth_range":prepared.interval,"depth_range_source":prepared.source,
                  "directions":{d:[] for d in volume.DIRECTIONS}}
        _,light,_,_,_,shadows = settings(recipe)
        for index,posed in enumerate(prepared.poses()):
            shadow = ShadowMap(posed,light) if shadows else None
            for direction in volume.DIRECTIONS:
                manifest,payloads = prepared.render(posed,index,direction,shadow)
                relative = Path(direction)/f"{index:02d}"
                folder = stage/relative
                folder.mkdir(parents=True)
                for key,raw in payloads.items():
                    (folder/(key+".png")).write_bytes(raw)
                raw = json_bytes(manifest)
                (folder/"manifest.json").write_bytes(raw)
                result["directions"][direction].append({
                    "frame":index,"atlas_rect":manifest["atlas_rect"],
                    "manifest":(relative/"manifest.json").as_posix(),"sha256":digest(raw)})
        if any(len(entries)!=clip["frameCount"] for entries in result["directions"].values()):
            raise ValueError("incomplete animation export")
        (stage/"animation_passes.json").write_bytes(json_bytes(result))
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        stage.rename(output)
        return result
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe",type=Path,required=True)
    parser.add_argument("--clip",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--size",type=int,default=96)
    parser.add_argument("--depth-range",nargs=2,type=float)
    parser.add_argument("--mask-spec",type=Path)
    args = parser.parse_args()
    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps(export(read(args.recipe),read(args.clip),args.output,args.size,
                            depth_range=args.depth_range,
                            mask_spec=read(args.mask_spec) if args.mask_spec else None),indent=2))


if __name__ == "__main__":
    main()
