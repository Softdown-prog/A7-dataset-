"""Versioned structural candidates for existing tree and house families.

New supervision is derived from the actual candidate, never copied from V1.
Original object recipes and public finish paths remain unchanged.
"""
import argparse
import json
from pathlib import Path
import random
import shutil
import tempfile
import numpy as np
from PIL import Image, ImageDraw
from . import __version__
from .batch import recipe_for as legacy_recipe, digest, json_bytes
from .composition import assemble
from .geometry import OBJECT_SPLITS
from .maps import encode, supervision_maps
from .materials import apply_material
from .object_finish import finish_recipe, render as finish_render, _render, FLAGS
from .quality_review import metrics

SCHEMA="A7_OBJECT_STRUCTURE_RECIPE_V1"
REPORT="A7_OBJECT_STRUCTURE_REVIEW_V1"
FAMILIES=("tree","house")
# ID, parent, formula, x, y, rx, ry, angle, depth, original color role, tint.
TREE=(
    ("trunk",None,"capsule",0,.32,.115,.45,0,.13,"trunk",1.),
    ("root_l","trunk","capsule",-.13,.65,.07,.18,.85,.085,"trunk",.81),
    ("root_r","trunk","capsule",.13,.65,.07,.18,-.85,.085,"trunk",.94),
    ("crown","trunk","scallop",0,-.25,.46,.40,0,.32,"crown",.90),
    ("left","crown","scallop",-.32,-.16,.27,.25,0,.25,"left",1.),
    ("right","crown","ellipsoid",.34,-.23,.26,.24,0,.27,"right",.91),
    ("top_l","crown","scallop",-.10,-.51,.25,.22,0,.28,"crown",1.07),
    ("top_r","crown","ellipsoid",.23,-.47,.23,.21,0,.27,"right",1.02),
    ("front","crown","scallop",.04,-.07,.28,.23,0,.25,"left",1.12),
    ("middle","crown","ellipsoid",-.11,-.30,.24,.21,0,.30,"crown",1.04),
)
HOUSE=(
    ("walls_side",None,"bevel",.45,.22,.20,.44,0,.14,"walls",.69),
    ("walls","walls_side","bevel",-.10,.24,.48,.47,0,.16,"walls",1.),
    ("chimney","walls","bevel",.32,-.30,.09,.27,0,.12,"walls",.82),
    ("roof","walls","roof",0,-.33,.75,.43,0,.24,"roof",1.),
    ("roof_eave","roof","capsule",0,.085,.72,.045,0,.065,"roof",.62),
    ("frame_left","walls","bevel",-.39,.29,.125,.13,0,.06,"door",.70),
    ("window_left","frame_left","bevel",-.39,.29,.085,.085,0,.04,"window_left",.84),
    ("frame_right","walls","bevel",.19,.29,.125,.13,0,.06,"door",.70),
    ("window_right","frame_right","bevel",.19,.29,.085,.085,0,.04,"window_right",.84),
    ("door_frame","walls","bevel",-.10,.47,.17,.24,0,.075,"door",.67),
    ("door","door_frame","bevel",-.10,.47,.125,.20,0,.065,"door",1.),
)

def validate(r):
    if (not isinstance(r,dict) or set(r)!={"schema","family","seed","size"}
            or r["schema"]!=SCHEMA or r["family"] not in FAMILIES
            or type(r["seed"]) is not int or type(r["size"]) is not int
            or not 64<=r["size"]<=256):
        raise ValueError("invalid train-only structural recipe")
    return r

def recipe_for(family,seed,size=96):
    return validate({"schema":SCHEMA,"family":family,"seed":seed,"size":size})

def resolve(r):
    r=validate(r); family=r["family"]; size=r["size"]
    index=tuple(OBJECT_SPLITS).index(family)
    local,base=legacy_recipe(r["seed"],index,size,"objects")
    by_role={p["id"]:p["primitive"] for p in base["parts"]}
    ref=by_role["trunk" if family=="tree" else "walls"]
    # Recover the original scale and translation, preserving paired composition
    # placement, light and material palette. Only the layout is a new contract.
    if family=="tree":
        sx,sy=ref["rx"]/.135,ref["ry"]/.48
        ox,oy=ref["center"][0],ref["center"][1]-.31*sy
        layout=TREE
    else:
        sx,sy=ref["rx"]/.59,ref["ry"]/.50
        ox,oy=ref["center"][0],ref["center"][1]-.24*sy
        layout=HOUSE
    rng=random.Random(local)
    parts=[]
    for role,parent,shape,x,y,rx,ry,angle,depth,color_role,tint in layout:
        src=by_role[color_role]
        p=apply_material({"formula":shape,"size":size,
                          "center":[x*sx+ox,y*sy+oy],"rx":rx*sx,"ry":ry*sy,
                          "angle":angle,"depth":depth,"light":base["light"]},
                         src["material"]["name"],rng.getrandbits(64))
        # Bounded per-cluster color variation, identical seed replays exactly.
        variation=rng.uniform(.95,1.05) if family=="tree" and color_role!="trunk" else 1.
        p["color"]=[round(min(255,c*tint*variation)) for c in src["color"]]
        parts.append({"id":role,"parent":parent,"primitive":p})
    candidate={**base,"parts":parts}
    # Full masks must overlap parents, visible labels must not disappear,
    # and no support may clip. This uses the existing strict assembler.
    assemble(candidate)
    return local,base,candidate

def render(r):
    local,base,candidate=resolve(r)
    rgba,albedo=_render(finish_recipe(candidate,local),structural=True)
    return {"image":rgba,"albedo":albedo,"geometry":candidate}

def review(output,seeds=(729,730,731),size=96):
    seeds=tuple(seeds)
    if not seeds or any(type(s) is not int for s in seeds) or len(set(seeds))!=len(seeds):
        raise ValueError("invalid review seeds")
    for family in FAMILIES:
        recipe_for(family,seeds[0],size)
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-structure-",dir=output.parent))
    records=[]
    try:
        (stage/"assets").mkdir()
        cell_w=max(170,size+20); cell_h=size+25
        sheet=Image.new("RGB",(2*cell_w,len(seeds)*len(FAMILIES)*cell_h),(36,39,43))
        draw=ImageDraw.Draw(sheet)
        for seed in seeds:
            for family in FAMILIES:
                r=recipe_for(family,seed,size)
                local,base,candidate=resolve(r)
                old=finish_render(finish_recipe(base,local))[0]
                new,albedo=_render(finish_recipe(candidate,local),structural=True)
                om,nm=old[...,3]>0,new[...,3]>0
                if np.array_equal(om,nm):
                    raise ValueError("structural candidate did not change support")
                _,mask,_,labels,_=assemble(candidate)
                if not np.array_equal(nm,mask):
                    raise ValueError("candidate maps and alpha disagree")
                key=digest(json_bytes(r)); assets={}
                maps={"legacy":encode(old),"candidate":encode(new),"albedo":encode(albedo),
                      **supervision_maps(candidate)}
                for kind,raw in maps.items():
                    rel=f"assets/{key}-{kind}.png"; (stage/rel).write_bytes(raw)
                    assets[kind]={"path":rel,"sha256":digest(raw)}
                for col,(name,img) in enumerate((("finish V1",old),("structure V1",new))):
                    x=col*cell_w; y=len(records)*cell_h
                    draw.text((x+4,y+3),f"{family} {seed} / {name}",fill=(240,240,240))
                    im=Image.fromarray(img); sheet.paste(im,(x+(cell_w-size)//2,y+20),im)
                records.append({"recipe":r,"split":"train","group_id":digest(json_bytes(base)),
                                "base_geometry":base,"candidate_geometry":candidate,
                                "assets":assets,"legacy":metrics(old),"candidate":metrics(new),
                                "support_iou":round(float((om&nm).sum()/(om|nm).sum()),6),
                                "visible_parts":[{"id":p["id"],"pixels":int((labels==i).sum())}
                                                 for i,p in enumerate(candidate["parts"],1)],
                                "geometry_maps":"candidate_recomputed",**FLAGS})
        sheet.save(stage/"pairs.png")
        report={"schema":REPORT,"generator":__version__,"seeds":list(seeds),"size":size,
                "baseline_revision":"8f693817e33681b7c31d3ec7b622f012a5e07abd",
                "baseline_review_artifact":16454432989,"records":records,
                "pairs_sha256":digest((stage/"pairs.png").read_bytes()),
                "test_accessed":False,**FLAGS}
        (stage/"review.json").write_bytes(json_bytes(report)+b"\n")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)
        return report
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True)
    p.add_argument("--seeds",type=int,nargs="+",default=[729,730,731])
    p.add_argument("--size",type=int,default=96)
    a=p.parse_args()
    try:
        report=review(a.output,a.seeds,a.size)
        print(json.dumps({k:v for k,v in report.items() if k!="records"}))
    except (ValueError,OSError,TypeError,KeyError) as exc:
        p.exit(2,f"structural review rejected: {exc}\n")

if __name__=="__main__":
    main()
