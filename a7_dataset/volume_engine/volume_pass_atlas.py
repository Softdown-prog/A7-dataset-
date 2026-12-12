"""Lossless paged atlases from an exported volumetric render-pass sequence.

One channel/page in memory, no new rasterization, no resize or alpha blending.
"""
import argparse
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import tempfile

import numpy as np
from PIL import Image

from ..batch import digest, json_bytes
from ..maps import encode
from . import volume_animation_passes as sequence
from . import volumetric as volume

SCHEMA = "A7_VOLUME_PASS_ATLAS_V1"
MAX_EDGE = 4096
FORMATS = {"beauty":"RGBA8","albedo":"RGBA8","normal":"RGBA8","emissive":"RGBA8",
           "camera_depth":"L16","coverage":"L8","part_ids":"L16","material_ids":"L16"}
# PNG IHDR bit depth and color type. Reject implicit conversions.
PNG_TYPES = {"RGBA8":(8,6),"L8":(8,0),"L16":(16,0)}
FLAGS = {"status":"review_required","art_approved":False,
         "training_approved":False,"runtime_promotion":False}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(root, name, sha=None, count=None, limit=8*1024*1024):
    path = root / name
    require(path.resolve().is_relative_to(root) and path.is_file(),
            "missing or external source file: "+name)
    with path.open("rb") as handle:
        raw = handle.read(limit+1)
    require(len(raw)<=limit, "source file too large: "+name)
    require(count is None or len(raw)==count, "source byte count mismatch: "+name)
    require(sha is None or digest(raw)==sha, "source hash mismatch: "+name)
    return raw


def review(manifest):
    require(all(manifest.get(k)==v and type(manifest.get(k)) is type(v)
                for k,v in FLAGS.items()),"expected unapproved review export")


def layout(size, count, edge):
    require(type(size) is int and 32<=size<=volume.MAX_FRAME_SIZE,"invalid frame size")
    require(type(count) is int and 4<=count<=32,"invalid frame count")
    require(type(edge) is int and 4*size<=edge<=MAX_EDGE,
            "page edge must fit four rows and be at most 4096")
    cols = edge//size
    return [(start,min(cols,count-start)) for start in range(0,count,cols)]


def pixels(raw, fmt, size):
    # PNG signature and IHDR, including dimensions and native sample format.
    require(len(raw)>=33 and raw[:8]==b"\x89PNG\r\n\x1a\n"
            and raw[12:16]==b"IHDR" and int.from_bytes(raw[8:12],"big")==13
            and tuple(raw[24:26])==PNG_TYPES[fmt],"unexpected PNG format")
    require(int.from_bytes(raw[16:20],"big")==size and
            int.from_bytes(raw[20:24],"big")==size,"unexpected PNG dimensions")
    with Image.open(BytesIO(raw)) as im:
        require(im.format=="PNG" and im.size==(size,size),"invalid frame PNG")
        a=np.array(im)
    shape=(size,size,4) if fmt=="RGBA8" else (size,size)
    require(a.shape==shape,"unexpected channel shape")
    if fmt=="L16":
        require(np.issubdtype(a.dtype,np.integer) and
                int(a.min())>=0 and int(a.max())<=65535,"invalid 16-bit pixels")
        return a.astype(np.uint16,copy=False)
    require(a.dtype==np.uint8,"invalid 8-bit pixels")
    return a


def load_source(root, edge):
    original=read(root,"animation_passes.json",limit=1024*1024)
    source=json.loads(original)
    review(source)
    require(source.get("schema")==sequence.SCHEMA and source.get("atlas_layout_only") is True,
            "expected frame sequence export")
    rows=list(volume.DIRECTIONS)
    require(source["row_order"]==rows,"unexpected direction order")
    size=source["size"][0]
    require(source["size"]==[size,size],"expected square frames")
    count=source["frame_count"]
    pages=layout(size,count,edge)
    require(source["atlas_size"]==[size*count,size*4],"unexpected source layout")
    interval=source["depth_range"]
    require(isinstance(interval,list) and len(interval)==2 and
            all(type(x) in (int,float) and math.isfinite(x) for x in interval)
            and interval[0]<interval[1] and math.isfinite(interval[1]-interval[0]),
            "invalid depth interval")
    inputs={}
    names=set(source["input_sha256"])
    require(names in ({"recipe.json","clip.json","request.json"},
                      {"recipe.json","clip.json","request.json","mask_spec.json"}),
            "unexpected source input inventory")
    for name,sha in source["input_sha256"].items():
        require(isinstance(sha,str) and len(sha)==64,"missing input hash")
        inputs[name]=read(root,name,sha,limit=1024*1024)
    recipe,clip,request=(json.loads(inputs[k]) for k in ("recipe.json","clip.json","request.json"))
    require(request=={"size":size,"depth_range":interval} and recipe["camera"]==source["camera"]
            and clip["id"]==source["clip_id"] and clip["frameCount"]==count
            and clip["frameDurationMs"]==source["frame_duration_ms"]
            and clip["loop"]==source["loop"],"source input mismatch")
    require(set(source["directions"])==set(rows),"unexpected directions")
    stable=None
    frames=[]
    mask_hash=digest(inputs["mask_spec.json"]) if "mask_spec.json" in inputs else None
    for row,direction in enumerate(rows):
        entries=source["directions"][direction]
        require(len(entries)==count,"incomplete direction")
        for index,entry in enumerate(entries):
            relative=f"{direction}/{index:02d}/manifest.json"
            rect=[index*size,row*size,size,size]
            require(entry["frame"]==index and entry["atlas_rect"]==rect
                    and entry["manifest"]==relative and isinstance(entry["sha256"],str)
                    and len(entry["sha256"])==64,"unexpected frame receipt")
            raw=read(root,relative,entry["sha256"],limit=1024*1024)
            m=json.loads(raw)
            review(m)
            require(m["schema"]=="A7_RENDER_PASSES_V1" and m["backend"]=="volume-zbuffer-v1"
                    and m["recipe_sha256"]==digest(inputs["recipe.json"])
                    and m["clip"]["sha256"]==digest(inputs["clip.json"])
                    and m["clip"]["id"]==clip["id"] and m["clip"]["frame_duration_ms"]==clip["frameDurationMs"]
                    and m["clip"]["time"]==index/(count if clip["loop"] else count-1)
                    and m["direction"]==direction and m["frame"]==index
                    and m["atlas_rect"]==rect and m["size"]==[size,size]
                    and m["crop"]==[0,0,size,size] and m["camera"]==source["camera"]
                    and m["camera_depth"]["range"]==interval and m["mask_spec_sha256"]==mask_hash,
                    "frame metadata mismatch")
            current={k:m[k] for k in ("environment","origin","pivot","normal","camera_depth",
                                       "coverage","ownership","emission","parts","materials","mask_groups")}
            require(stable is None or current==stable,"inconsistent shared frame metadata")
            stable=current
            channels=m["channels"]
            require({k for k,v in channels.items() if v["available"]}==set(FORMATS),
                    "unexpected available channels")
            for key,fmt in FORMATS.items():
                p=channels[key]
                require(p["format"]==fmt and p["path"]==key+".png"
                        and type(p["bytes"]) is int and 0<p["bytes"]<=8*1024*1024
                        and isinstance(p["sha256"],str) and len(p["sha256"])==64,
                        "invalid channel receipt")
            frames.append({"direction":direction,"frame":index,"row":row,
                           "source_manifest_sha256":digest(raw),"alpha_bbox":m["alpha_bbox"],
                           "channels":{k:channels[k] for k in FORMATS}})
    return source,original,inputs,stable,frames,pages


def export(source, output, *, max_edge=MAX_EDGE):
    """Write only to a new directory; all page bytes are validated before publish."""
    root=Path(source).resolve()
    output=Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    require(root.is_dir(),"missing source sequence")
    source,original,inputs,shared,frames,pages=load_source(root,max_edge)
    size=source["size"][0]
    count=source["frame_count"]
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-pass-atlas-",dir=output.parent))
    try:
        result={"schema":SCHEMA,**FLAGS,"source_sha256":digest(original),
                "input_sha256":source["input_sha256"],"clip_id":source["clip_id"],
                "frame_count":count,"frame_duration_ms":source["frame_duration_ms"],
                "loop":source["loop"],"frame_size":[size,size],"row_order":source["row_order"],
                "camera":source["camera"],"shared":shared,"max_page_edge":max_edge,
                "channels":FORMATS,"unavailable":{"height":"not_an_analytic_height_field"},
                "pages":[],"frames":[],"packing":"fixed_cells_no_padding_no_resize"}
        for name,raw in inputs.items():
            (stage/name).write_bytes(raw)
        (stage/"source-animation.json").write_bytes(original)
        for page,(first,n) in enumerate(pages):
            page_dir=stage/f"page-{page:02d}"
            page_dir.mkdir()
            page_info={"page":page,"first_frame":first,"frame_count":n,
                       "size":[n*size,4*size],"images":{}}
            selected=[f for f in frames if first<=f["frame"]<first+n]
            for key,fmt in FORMATS.items():
                shape=(4*size,n*size,4) if fmt=="RGBA8" else (4*size,n*size)
                atlas=np.zeros(shape,dtype=np.uint16 if fmt=="L16" else np.uint8)
                for f in selected:
                    p=f["channels"][key]
                    name=f'{f["direction"]}/{f["frame"]:02d}/{key}.png'
                    raw=read(root,name,p["sha256"],p["bytes"])
                    tile=pixels(raw,fmt,size)
                    x=(f["frame"]-first)*size
                    y=f["row"]*size
                    atlas[y:y+size,x:x+size]=tile
                raw=encode(atlas)
                # Verify output sample format and pixels without retaining a second atlas
                # across channels; PNG encoding does not apply color conversion.
                require(tuple(raw[24:26])==PNG_TYPES[fmt],"atlas PNG format changed")
                path=page_dir/(key+".png")
                path.write_bytes(raw)
                page_info["images"][key]={"path":path.relative_to(stage).as_posix(),
                    "format":fmt,"color_space":selected[0]["channels"][key]["color_space"],
                    "bytes":len(raw),"sha256":digest(raw)}
                del atlas,raw,tile
            result["pages"].append(page_info)
            for f in selected:
                result["frames"].append({"direction":f["direction"],"frame":f["frame"],
                    "page":page,"rect":[(f["frame"]-first)*size,f["row"]*size,size,size],
                    "alpha_bbox":f["alpha_bbox"],"source_manifest_sha256":f["source_manifest_sha256"],
                    "source_png_sha256":{k:p["sha256"] for k,p in f["channels"].items()}})
        (stage/"atlas.json").write_bytes(json_bytes(result))
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        stage.rename(output)
        return result
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--max-edge",type=int,default=MAX_EDGE)
    args=parser.parse_args()
    result=export(args.source,args.output,max_edge=args.max_edge)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
