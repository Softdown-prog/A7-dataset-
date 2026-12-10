"""Opt-in edge-only supersampling for primitive and rock review candidates.

Coverage is separate from center-sampled geometry. No legacy map mutation,
no filtering of categorical part/material labels, no trainer integration.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import tempfile
import numpy as np
from PIL import Image, ImageDraw
from . import __version__, primitive_finish, rock_finish_review
from .batch import digest, json_bytes
from .maps import encode, supervision_maps

SCHEMA="A7_EDGE_COVERAGE_RECIPE_V1"
REPORT="A7_EDGE_COVERAGE_REVIEW_V1"
FLAGS={"art_approved":False,"training_approved":False}

def validate(recipe):
    if not isinstance(recipe,dict) or set(recipe)!={"schema","source","factor","recipe"} or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid coverage recipe")
    f=recipe["factor"]
    if type(f) is not int or f not in (2,4):
        raise ValueError("factor must be 2 or 4")
    r=recipe["recipe"]
    if recipe["source"]=="primitive":
        primitive_finish.validate(r)
    elif recipe["source"]=="rock":
        rock_finish_review.validate(r)
    else:
        raise ValueError("unsupported review source")
    if r["base"]["size"]*f>256:
        raise ValueError("supersampled canvas exceeds existing renderer contract")
    return recipe

def srgb_to_linear(rgb):
    return np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)

def linear_to_srgb(rgb):
    rgb=np.clip(rgb,0,1)
    return np.where(rgb<=.0031308,rgb*12.92,1.055*rgb**(1/2.4)-.055)

def edge_only(native, high, factor):
    if (type(factor) is not int or factor not in (2,4) or native.dtype!=np.uint8
            or high.dtype!=np.uint8 or native.ndim!=3 or native.shape[2]!=4
            or high.shape!=(native.shape[0]*factor,native.shape[1]*factor,4)):
        raise ValueError("invalid supersampling arrays")
    if not all(np.isin(a[...,3],(0,255)).all() for a in (native,high)):
        raise ValueError("binary input alpha required")
    h,w=native.shape[:2]
    alpha=(high[...,3]>0).reshape(h,factor,w,factor)
    counts=alpha.sum(axis=(1,3))
    coverage=np.rint(counts*255/(factor*factor)).astype(np.uint8)
    rgb=srgb_to_linear(high[...,:3].astype(float)/255).reshape(h,factor,w,factor,3)
    premult=(rgb*alpha[...,None]).sum(axis=(1,3))
    average=np.divide(premult,counts[...,None],out=np.zeros_like(premult),where=counts[...,None]>0)
    filtered=np.rint(linear_to_srgb(average)*255).astype(np.uint8)
    out=np.zeros_like(native)
    out[...,:3]=filtered
    out[...,3]=coverage
    # Fully covered native foreground remains bit-identical. Only coverage
    # disagreement and partially covered pixels use the subpixel colors.
    core=(counts==factor*factor)&(native[...,3]==255)
    out[core]=native[core]
    out[coverage==0]=0
    return out,coverage

def render(recipe):
    r=validate(recipe); low=r["recipe"]; high=deepcopy(low)
    high["base"]["size"]*=r["factor"]
    if r["source"]=="primitive":
        native,albedo=primitive_finish.render(low)
        detailed,_=primitive_finish.render(high)
        maps={**supervision_maps(low["base"]),"albedo":encode(albedo)}
    else:
        arrays=rock_finish_review.render(low)
        native=arrays["image"]
        detailed=rock_finish_review.render(high)["image"]
        maps={k:encode(v) for k,v in arrays.items() if k!="image"}
    image,coverage=edge_only(native,detailed,r["factor"])
    if not (coverage>0).any() or (coverage[[0,-1],:]>0).any() or (coverage[:,[0,-1]]>0).any():
        raise ValueError("empty or clipped coverage")
    return native,image,coverage,maps

def cases(seed,size,factor):
    for label,r in primitive_finish.cases(seed,size):
        yield "primitive/"+label,{"schema":SCHEMA,"source":"primitive","factor":factor,"recipe":r}
    for family in rock_finish_review.FAMILIES:
        yield "rock/"+family,{"schema":SCHEMA,"source":"rock","factor":factor,
                              "recipe":rock_finish_review.recipe_for(family,seed,size)}

def diagnostics(native,image,coverage):
    mask=native[...,3]>0
    threshold=coverage>=128
    core=mask&(coverage==255)
    partial=(coverage>0)&(coverage<255)
    if not np.array_equal(native[core],image[core]) or (image[coverage==0]!=0).any():
        raise ValueError("edge-only invariant violated")
    return {"partial_alpha_pixels":int(partial.sum()),"unchanged_core_pixels":int(core.sum()),
            "threshold_support_iou":round(float((mask&threshold).sum()/(mask|threshold).sum()),6),
            "native_support_pixels":int(mask.sum()),
            "coverage_area_pixels":round(float(coverage.astype(float).sum()/255),4),
            "native_rgba_sha256":digest(native.tobytes()),"candidate_rgba_sha256":digest(image.tobytes())}

def review(output,seed=729,size=96,factor=2):
    if type(seed) is not int or type(size) is not int or not 64<=size<=256:
        raise ValueError("invalid review configuration")
    rows=list(cases(seed,size,factor))
    for _,r in rows:
        validate(r)
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-coverage-",dir=output.parent))
    try:
        (stage/"assets").mkdir()
        # Native and AA shown on both dark and light backgrounds at 2x nearest
        # zoom, so halos and detail loss cannot hide behind one background.
        tile=size*2; cell=max(tile+12,190); cell_h=tile+25
        sheet=Image.new("RGB",(4*cell,len(rows)*cell_h),(36,39,43))
        draw=ImageDraw.Draw(sheet)
        records=[]
        for j,(label,r) in enumerate(rows):
            native,image,coverage,maps=render(r)
            key=digest(json_bytes(r)); assets={}
            encoded={"native":encode(native),"candidate":encode(image),"coverage":encode(coverage),
                     **{f"native_{k}":v for k,v in maps.items()}}
            for kind,raw in encoded.items():
                rel=f"assets/{key}-{kind}.png"; (stage/rel).write_bytes(raw)
                assets[kind]={"path":rel,"sha256":digest(raw)}
            for col,(name,array,bg) in enumerate((("native",native,(36,39,43)),
                    ("coverage",image,(36,39,43)),("native",native,(220,220,220)),
                    ("coverage",image,(220,220,220)))):
                x=col*cell; y=j*cell_h
                draw.text((x+4,y+3),label+" / "+name,fill=(240,240,240))
                im=Image.fromarray(array).resize((tile,tile),Image.Resampling.NEAREST)
                panel=Image.new("RGB",(tile,tile),bg);panel.paste(im,(0,0),im)
                sheet.paste(panel,(x+(cell-tile)//2,y+20))
            records.append({"label":label,"recipe":r,"split":"train",
                            "group_id":digest(json_bytes(r["recipe"])),"assets":assets,
                            "geometry_maps":"native_center_sampled_not_candidate_coverage",
                            **diagnostics(native,image,coverage),**FLAGS})
        sheet.save(stage/"pairs.png")
        report={"schema":REPORT,"generator":__version__,"seed":seed,"size":size,"factor":factor,
                "records":records,"pairs_sha256":digest((stage/"pairs.png").read_bytes()),
                "baseline_revision":"0dad4c6bd4b1312e44513b403bf9fc2a81c50c4c",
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
    p.add_argument("--seed",type=int,default=729)
    p.add_argument("--size",type=int,default=96)
    p.add_argument("--factor",type=int,choices=(2,4),default=2)
    a=p.parse_args()
    try:
        r=review(a.output,a.seed,a.size,a.factor)
        print(json.dumps({k:v for k,v in r.items() if k!="records"}))
    except (ValueError,OSError,KeyError,TypeError) as e:
        p.exit(2,f"edge coverage rejected: {e}\n")

if __name__=="__main__":
    main()
