"""Deterministic, editable temporal studies built from the static effect operators."""
import argparse
import base64
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import shutil
import tempfile

from . import drawing_lab as dl
from . import drawing_fire, drawing_smoke, drawing_water, drawing_slime, drawing_orb

SCHEMA = "A7_DRAWING_EFFECT_ANIMATION_V1"
MOTION_SCHEMA = "A7_DRAWING_EFFECT_ANIMATION_V2"
RESULT = "A7_DRAWING_EFFECT_FRAME_V1"
EXPORT = "A7_DRAWING_EFFECT_SEQUENCE_V1"
FLAGS = {"status":"review_required","art_approved":False,
         "training_approved":False,"runtime_promotion":False}
# Scalar controls only. Discrete topology, seed, position and direction stay fixed.
OPERATORS = {
    "fire":(drawing_fire,("fuel","temperature","turbulence")),
    "smoke":(drawing_smoke,("density","turbulence","dissipation","spread")),
    "water":(drawing_water,("amplitude","reflection","translucency")),
    "slime":(drawing_slime,("viscosity","surface_tension","translucency")),
    "orb":(drawing_orb,("opacity","core")),
}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def capabilities():
    return {"schema":SCHEMA,"resultSchema":RESULT,"sequenceSchema":EXPORT,
            "motionSchema":MOTION_SCHEMA,"motionFamilies":["fire","smoke"],
            "families":{k:{"recipe_schema":v[0].SCHEMA,"tracks":list(v[1])}
                        for k,v in OPERATORS.items()},
            "frameRange":[4,32],"frameDurationMs":[20,1000],"sizeRange":[16,512],
            "interpolation":"smoothstep","waterPhaseCycles":[0,4],
            "previewEndpoint":"/api/v1/drawing-lab/effects/animation-preview",
            "exampleEndpoint":"/api/v1/drawing-lab/effects/animation-example",
            "export":"cli","persistent":False,"training":False}


def validate(clip):
    fields={"schema","family","recipe","width","height","frame_count",
            "frame_duration_ms","loop","tracks","wave_cycles"}
    require(isinstance(clip,dict),"invalid effect animation schema")
    organic=clip.get("schema")==MOTION_SCHEMA
    require(set(clip)==(fields|{"motion"} if organic else fields)
            and clip["schema"] in (SCHEMA,MOTION_SCHEMA),"invalid effect animation schema")
    family=clip["family"]
    require(isinstance(family,str) and family in OPERATORS,"unknown animated family")
    if organic:
        motion=clip["motion"]
        require(family in ("fire","smoke") and isinstance(motion,dict)
                and set(motion)=={"cycles","strength"},"invalid organic motion family or fields")
        require(type(motion["cycles"]) is int and 1<=motion["cycles"]<=4
                and type(motion["strength"]) in (int,float)
                and math.isfinite(motion["strength"]) and 0<=motion["strength"]<=1,
                "invalid organic motion controls")
    operator,allowed=OPERATORS[family]
    operator.parameters(clip["recipe"])
    for key in ("width","height"):
        require(type(clip[key]) is int and 16<=clip[key]<=512,"invalid canvas dimension")
    require(type(clip["frame_count"]) is int and 4<=clip["frame_count"]<=32,
            "invalid frame count")
    require(type(clip["frame_duration_ms"]) is int and 20<=clip["frame_duration_ms"]<=1000,
            "invalid frame duration")
    require(type(clip["loop"]) is bool,"invalid loop flag")
    cycles=clip["wave_cycles"]
    require(type(cycles) is int and 0<=cycles<=4 and (family=="water" or cycles==0),
            "invalid water wave cycles")
    tracks=clip["tracks"]
    require(isinstance(tracks,dict) and tracks.keys()<=set(allowed)
            and (tracks or cycles or organic),"invalid or empty animation tracks")
    for key,keys in tracks.items():
        require(isinstance(keys,list) and 2<=len(keys)<=16,"invalid track length")
        last=-1
        for item in keys:
            require(isinstance(item,list) and len(item)==2,"expected time/value pair")
            t,v=item
            require(type(t) in (int,float) and type(v) in (int,float)
                    and math.isfinite(t) and math.isfinite(v)
                    and last<t<=1 and 0<=v<=1,"invalid keyframe")
            if family=="orb" and key=="core":
                require((v>0)==(clip["recipe"]["core"]>0),
                        "orb core track cannot create or remove a layer")
            last=t
        require(keys[0][0]==0 and keys[-1][0]==1 and keys[0][1]==clip["recipe"][key],
                "track must start at base value and span 0..1")
        require(not clip["loop"] or keys[-1][1]==keys[0][1],"loop endpoints must match")
    return clip


def value_at(keys,t):
    for (a,v),(b,w) in zip(keys,keys[1:]):
        if t<=b:
            if t==a:
                return v
            if t==b:
                return w
            q=(t-a)/(b-a)
            return v+(w-v)*q*q*(3-2*q)
    return keys[-1][1]


def _scene(clip,t):
    recipe=deepcopy(clip["recipe"])
    for key,keys in clip["tracks"].items():
        recipe[key]=value_at(keys,t)
    family=clip["family"]
    operator=OPERATORS[family][0]
    if clip["schema"]==MOTION_SCHEMA:
        motion=clip["motion"]
        layers=operator.make_layers(recipe,phase=(t*motion["cycles"])%1,
                                    strength=motion["strength"])
    elif family=="water":
        phase=math.tau*((t*clip["wave_cycles"])%1)
        layers=operator.make_layers(recipe,wave_phase=phase)
    elif family=="slime":
        layers=[operator.make_layer(recipe)]
    else:
        layers=operator.make_layers(recipe)
    scene={"schema":dl.SCHEMA,"width":clip["width"],"height":clip["height"],"layers":layers}
    return dl.validate(scene),recipe


def scene_at(clip,t):
    validate(clip)
    require(type(t) in (int,float) and math.isfinite(t) and 0<=t<=1,"invalid normalized time")
    return _scene(clip,t)


def frame_time(clip,index):
    count=clip["frame_count"]
    require(type(index) is int and 0<=index<count,"invalid frame index")
    return index/(count if clip["loop"] else count-1)


def validate_timeline(clip):
    """Preflight sampled topology and exact loop endpoints, without rasterization."""
    validate(clip)
    first,_=_scene(clip,0)
    def topology(scene):
        return [(layer["id"],layer["kind"],layer.get("clips",[]))
                for layer in scene["layers"]]
    expected=topology(first)
    for index in range(1,clip["frame_count"]):
        current,_=_scene(clip,frame_time(clip,index))
        require(topology(current)==expected,"effect layer topology changed")
    end,_=_scene(clip,1)
    require(topology(end)==expected,"effect endpoint topology changed")
    if clip["loop"]:
        require(first==end,"effect loop endpoints differ")
    return {"layer_ids":[item[0] for item in expected],"sampled_frames":clip["frame_count"],
            "endpoint_scene_equal":first==end,"topology_stable":True}


def _frame(clip,index):
    t=frame_time(clip,index)
    scene,recipe=_scene(clip,t)
    result=dl.preview({"scene":scene})
    raw=base64.b64decode(result["image"]["png_base64"],validate=True)
    require(result["scene_sha256"]==digest(canonical(scene)) and
            result["image"]["sha256"]==digest(raw),"native frame receipt mismatch")
    return {"schema":RESULT,**FLAGS,"clip_sha256":digest(canonical(clip)),
            "frame":index,"time":t,"time_ms":index*clip["frame_duration_ms"],
            "size":[clip["width"],clip["height"]],"origin":"top_left",
            "scene":scene,"recipe":recipe,"scene_sha256":result["scene_sha256"],
            "image":{**result["image"],"format":"RGBA8","bytes":len(raw)},
            "typescript":result["typescript"]}


def preview(data):
    require(isinstance(data,dict) and set(data)=={"clip","frame"},"expected clip and frame")
    clip=validate(data["clip"])
    return _frame(clip,data["frame"])


def export(clip,output):
    validate_timeline(clip)
    output=Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-effect-sequence-",dir=output.parent))
    try:
        raw=canonical(clip)
        (stage/"clip.json").write_bytes(raw)
        manifest={"schema":EXPORT,**FLAGS,"clip_sha256":digest(raw),"family":clip["family"],
                  "size":[clip["width"],clip["height"]],"frame_count":clip["frame_count"],
                  "frame_duration_ms":clip["frame_duration_ms"],"loop":clip["loop"],
                  "duration_ms":clip["frame_count"]*clip["frame_duration_ms"],
                  "origin":"top_left","crop":"full_canvas","frames":[]}
        for index in range(clip["frame_count"]):
            frame=_frame(clip,index)
            folder=stage/f"frame-{index:02d}"
            folder.mkdir()
            payloads={"scene.json":canonical(frame["scene"]),
                      "recipe.json":canonical(frame["recipe"]),
                      "beauty.png":base64.b64decode(frame["image"]["png_base64"],validate=True),
                      "draw.ts":frame["typescript"].encode("utf-8")}
            files={}
            for name,value in payloads.items():
                path=folder/name
                path.write_bytes(value)
                files[name]={"path":path.relative_to(stage).as_posix(),"bytes":len(value),
                             "sha256":digest(value)}
            manifest["frames"].append({"frame":index,"time":frame["time"],"time_ms":frame["time_ms"],
                                      "files":files})
        (stage/"sequence.json").write_bytes(canonical(manifest))
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        stage.rename(output)
        return manifest
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def example(family="fire"):
    require(isinstance(family,str) and family in OPERATORS,"unknown animated family")
    recipes={
        "fire":{"schema":drawing_fire.SCHEMA,"prefix":"flame","origin":[48,76],
                "rise":[0,-1],"size":[36,48],"fuel":.85,"temperature":.75,
                "turbulence":.65,"tongues":3,"embers":3,"seed":42},
        "smoke":{"schema":drawing_smoke.SCHEMA,"prefix":"smoke","origin":[48,78],
                 "drift":[0,-1],"length":48,"radius":9,"spread":.7,"density":.65,
                 "turbulence":.5,"dissipation":.8,"color":"#66717a","seed":42,"puffs":8},
        "water":{"schema":drawing_water.SCHEMA,"prefix":"pond","center":[48,48],
                 "size":[70,40],"flow":[1,0],"color":"#3989b9","seed":42,"ripples":6,
                 "amplitude":.65,"reflection":.7,"translucency":.4},
        "slime":{"schema":drawing_slime.SCHEMA,"layer_id":"body","center":[48,48],
                 "size":[55,39],"color":"#69b74d","seed":42,"lobes":4,"viscosity":.65,
                 "surface_tension":.55,"translucency":.4,"light":[-1,-1]},
        "orb":{"schema":drawing_orb.SCHEMA,"prefix":"orb","center":[48,48],
               "radius":22,"color":"#3cbbef","opacity":.85,"core":.8,"glow":0,
               "filaments":2,"seed":729,"light":[-1,-1]}}
    peaks={"fire":{"fuel":.62,"turbulence":.95},"smoke":{"density":.4,"turbulence":.9},
           "water":{"reflection":.45},"slime":{"viscosity":.15,"surface_tension":.1},
           "orb":{"core":.3,"opacity":.65}}
    recipe=recipes[family]
    # Stagger the controls in the review presets rather than replaying the
    # first half in reverse. Existing saved clips keep their explicit times.
    peak_times={"fire":{"turbulence":.46},"smoke":{"turbulence":.46},
                "slime":{"viscosity":.46,"surface_tension":.54},
                "orb":{"core":.46}}
    tracks={k:[[0,recipe[k]],[peak_times.get(family,{}).get(k,.5),v],[1,recipe[k]]]
            for k,v in peaks[family].items()}
    return {"schema":SCHEMA,"family":family,"recipe":recipe,"width":96,"height":96,
            "frame_count":12,"frame_duration_ms":100,"loop":True,"tracks":tracks,
            "wave_cycles":1 if family=="water" else 0}


def organic_example(family="fire"):
    require(family in ("fire","smoke"),"organic preset requires fire or smoke")
    clip=example(family)
    clip["schema"]=MOTION_SCHEMA
    clip["motion"]={"cycles":1,"strength":.8}
    clip["tracks"]={}
    clip["frame_count"]=24
    clip["frame_duration_ms"]=60
    return clip


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--clip",type=Path)
    group.add_argument("--family",choices=tuple(OPERATORS))
    parser.add_argument("--organic",action="store_true",help="use an organic fire or smoke preset")
    args=parser.parse_args()
    if args.organic and args.clip:
        parser.error("--organic requires --family; clips carry their own schema")
    clip=json.loads(args.clip.read_text(encoding="utf-8")) if args.clip else (organic_example(args.family) if args.organic else example(args.family))
    print(json.dumps(export(clip,args.output),indent=2))


if __name__=="__main__":
    main()
