"""Manual review of real temporal effect frames, without promotion or persistence."""
import argparse
import base64
import json
import platform
from io import BytesIO
from pathlib import Path
from time import perf_counter

import numpy as np
import PIL
from PIL import Image

from . import drawing_effect_animation as temporal
from .effect_quality import Quality

SCHEMA = "A7_EFFECT_TEMPORAL_REVIEW_V1"


def pixels(raw, size):
    if (len(raw)<33 or raw[:16]!=b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
            or tuple(raw[24:26])!=(8,6)
            or [int.from_bytes(raw[i:i+4],"big") for i in (16,20)]!=size):
        raise ValueError("expected native RGBA8 PNG of clip dimensions")
    with Image.open(BytesIO(raw)) as image:
        if image.format!="PNG" or image.mode!="RGBA" or list(image.size)!=size:
            raise ValueError("invalid native image")
        return np.array(image)


def review(clip, *, composite=False):
    start=perf_counter()
    if composite:
        from .graphics_core import effect_animation as animation, effect_integrity
        prepared=animation.Prepared(clip)
        effect=prepared.clip["effect"]
        channels=("effects","composite","effect_emissive","visible_effect_emissive","base_relit")
    else:
        effect=temporal.validate(clip)
        channels=("effects",)
    timeline=temporal.validate_timeline(effect)
    size=[effect["width"],effect["height"]]
    metrics={key:Quality(effect["loop"]) for key in channels}
    timings=[]
    integrity_frames=[]
    total_bytes={key:0 for key in channels}
    preparation_ms=(perf_counter()-start)*1000
    for index in range(effect["frame_count"]):
        begin=perf_counter()
        if composite:
            frame_report,_,raw=prepared.frame(index)
        else:
            frame=temporal.preview({"clip":effect,"frame":index})
            raw={"effects":base64.b64decode(frame["image"]["png_base64"],validate=True)}
        render_ms=(perf_counter()-begin)*1000
        if composite:
            _,base_manifest,native,base_raw,_,_=prepared.base
            integrity_frames.append(effect_integrity.audit(frame_report['composition'],raw,
                                                           base_manifest,native,base_raw))
        for key in channels:
            metrics[key].add(pixels(raw[key],size))
            total_bytes[key]+=len(raw[key])
        timings.append(render_ms)
    return {"schema":SCHEMA,**temporal.FLAGS,"mode":"composite" if composite else "isolated",
            "clip_sha256":temporal.digest(temporal.canonical(clip)),
            "family":effect["family"],"loop":effect["loop"],"timeline":timeline,
            "frame_duration_ms":effect["frame_duration_ms"],
            "metric":"sRGB premultiplied RGBA8 absolute mean on union of visible pixels",
            "channels":{key:metric.report() for key,metric in metrics.items()},
            "encoded_bytes":total_bytes,"preparation_ms":preparation_ms,"frame_render_ms":timings,
            "wall_ms":(perf_counter()-start)*1000,
            "environment":{"python":platform.python_version(),"numpy":np.__version__,
                           "pillow":PIL.__version__},
            "composition_integrity":integrity_frames if composite else None,
            "decision":"manual_review_required"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--clip",type=Path)
    source.add_argument("--family",choices=tuple(temporal.OPERATORS))
    parser.add_argument("--composite",action="store_true")
    args=parser.parse_args()
    if args.clip:
        clip=json.loads(args.clip.read_text(encoding="utf-8"))
    elif args.composite:
        from .graphics_core import effect_animation
        clip=effect_animation.example(args.family)
    else:
        clip=temporal.example(args.family)
    print(json.dumps(review(clip,composite=args.composite),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
