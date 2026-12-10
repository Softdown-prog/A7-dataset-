"""Versioned primitive finish candidates. Original geometry and supervision preserved."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
import numpy as np
from PIL import Image, ImageDraw
from . import __version__
from .batch import recipe_for, digest, json_bytes
from .geometry import EXTENDED_SPLITS
from .materials import MATERIALS, validate_material
from .maps import encode, supervision_maps
from .render import fields, render as legacy_render
from .organic_rock import noise
from .quality_review import metrics

SCHEMA="A7_PRIMITIVE_FINISH_RECIPE_V1"
REPORT="A7_PRIMITIVE_FINISH_REVIEW_V1"
# Decoded RGBA from the verified V0.8.1 CI artifact, seed 729, size 96.
BASELINE={
    "ellipsoid":"47248a6b4e923404ea3d91e99a27d0005343948eea990f725aa6235c9e285b57",
    "capsule":"d294612e497b70eed83726c073d26e1f93db2ac752eeb849fdda0012e14c448b",
    "bevel":"d4c0e43da7629c9de5c21656ff41179f891c766afd2f64def62d871fd9e67bdf",
    "diamond":"abe5c985eca22e4bed182a8432cdc07afc26cd259bcf44ada132d4ab768d1c5a",
    "hexagon":"499c40dc38b7e1521cb6b88eae6d1e5923aea8cb92845701c6ffcfc5876f056f",
    "cross":"1590e63ea7a8752777a6263a7951a4f415b7a72d76bef414d488e2127ee136e9",
    "wood":"ed806a36d6835407ddf6184386a9843554dfbb119562dfb8bec3983343c54630",
    "metal":"79ea26554c112330d264af3ccdf87a1cbe10abfd7a65c7b03b5aa044b5543435",
    "stone":"f33c46e4ee33049563d17b29b9a92e4fd83c029811eea035315c9f2f324c2cba",
    "leather":"20d4e7257a6255e2718fb34bdf54daa86489d2e022615d0d73de24535c6df4f9",
    "fabric":"849c0a291db95f28dea23248d1869ac64fa20821000e1499ac59adc726df948f",
}
BASE_KEYS={"formula","size","rx","ry","depth","angle","color","light","ambient","specular"}
FLAGS={"art_approved":False,"training_approved":False}

def number(v,lo,hi):
    return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi

def validate(r):
    if not isinstance(r,dict) or set(r)!={"schema","base","texture_seed"} or r["schema"]!=SCHEMA or type(r["texture_seed"]) is not int:
        raise ValueError("invalid primitive finish")
    b=r["base"]
    if not isinstance(b,dict) or set(b) not in (BASE_KEYS,BASE_KEYS|{"material"}):
        raise ValueError("invalid primitive base")
    if not isinstance(b["formula"],str) or EXTENDED_SPLITS.get(b["formula"])!="train":
        raise ValueError("candidate restricted to official train families")
    if type(b["size"]) is not int or not 64<=b["size"]<=256:
        raise ValueError("invalid canvas")
    for k,lo,hi in (("rx",.26,.60),("ry",.30,.60),("depth",.12,.46),("angle",-math.pi,math.pi),
                    ("ambient",.15,.65),("specular",0,.50)):
        if not number(b[k],lo,hi):
            raise ValueError("invalid base "+k)
    for key,lo,hi in (("color",0,255),("light",-1,1)):
        if not isinstance(b[key],list) or len(b[key])!=3 or not all(number(v,lo,hi) for v in b[key]):
            raise ValueError("invalid base "+key)
    if b["light"][2]<=0 or abs(sum(v*v for v in b["light"])-1)>1e-6:
        raise ValueError("invalid light")
    if "material" in b:
        validate_material(b)
    return r

def finish_recipe(base,seed):
    return validate({"schema":SCHEMA,"base":base,"texture_seed":seed})

def render(r):
    r=validate(r); b=r["base"]; n=b["size"]
    height,mask,normals=fields(b)
    axis=(np.arange(n,dtype=np.float64)+.5)*2/n-1
    x,y=np.meshgrid(axis,axis); a=b["angle"]
    u=(x*np.cos(a)+y*np.sin(a))/b["rx"]; v=(-x*np.sin(a)+y*np.cos(a))/b["ry"]
    g=random.Random(r["texture_seed"])
    low=noise(u,v,2.2,g); mid=noise(u,v,6,g); grain=noise(u,v,13,g)
    # Fine-scale detail fades where the smallest radius cannot resolve it.
    fine=noise(u,v,24,g)*min(1,n*min(b["rx"],b["ry"])/45)
    material=b.get("material",{}).get("name","plain")
    phase=b.get("material",{}).get("phase",0.)
    strength=b.get("material",{}).get("strength",0.)
    frequency=b.get("material",{}).get("frequency",7.)
    variation=np.zeros_like(u); rough=np.full_like(u,.45)
    if material=="wood":
        flow=u+.10*np.sin(3*v+phase)+.12*low
        fiber=np.sin(frequency*3*flow+2*mid+phase)
        knots=np.exp(-((u-.27)**2+(v+.20)**2)/.075)
        variation=strength*(.32*fiber+.34*mid+.24*grain-.30*knots)
        rough=np.clip(.62+.14*mid+.06*fine,.25,.85)
    elif material=="metal":
        brushing=noise(u*3,v*.35,8,g)
        variation=strength*(.22*brushing+.14*low+.08*fine)
        rough=np.clip(.23+.08*brushing+.04*mid,.12,.48)
    elif material=="stone":
        vein=np.exp(-((u+.35*v+.15*low)/.085)**2)
        variation=strength*(.52*mid+.35*grain+.18*fine-.38*vein)
        rough=np.clip(.72+.12*grain,.42,.93)
    elif material=="leather":
        # Irregular pores, not a repeated checkerboard.
        pores=np.clip(-grain-.22,0,1)
        variation=strength*(.48*low+.32*mid-.58*pores+.15*fine)
        rough=np.clip(.61+.12*mid,.35,.85)
    elif material=="fabric":
        warp=np.sin(frequency*4*u+phase+.35*mid)
        weft=np.sin(frequency*4*v-phase+.35*mid)
        attenuation=min(1.,n*min(b["rx"],b["ry"])/40)
        variation=strength*(.19*(warp+weft)*attenuation+.22*warp*weft*attenuation+.30*mid+.15*grain)
        rough=np.clip(.79+.06*grain,.58,.95)
    albedo=np.clip(np.asarray(b["color"],dtype=float)*(1+variation[...,None]),0,255)
    light=np.asarray(b["light"],dtype=float)
    diffuse=np.clip(normals@light,0,1)
    half=light+np.array([0.,0.,1.]); half/=np.linalg.norm(half)
    exponent=8+54*(1-rough)**2
    spec=np.clip(normals@half,0,1)**exponent*b["specular"]*(1-.60*rough)
    # Soft, bounded reflected light at grazing angles; no fake cast shadow.
    bounce=.055*(1-normals[...,2])*(1-diffuse)
    illumination=np.clip(b["ambient"]+(1-b["ambient"])*diffuse+bounce,0,1)
    rgb=np.clip(albedo*illumination[...,None]+spec[...,None]*255,0,255)
    rgba=np.zeros((*mask.shape,4),dtype=np.uint8)
    rgba[mask,:3]=np.rint(rgb).astype(np.uint8)[mask]; rgba[mask,3]=255
    albedo[~mask]=0
    return rgba,np.rint(albedo).astype(np.uint8)

def cases(seed,size):
    families=tuple(EXTENDED_SPLITS)
    for index,family in enumerate(families):
        if EXTENDED_SPLITS[family]=="train":
            local,b=recipe_for(seed,index,size,"extended")
            yield family,finish_recipe(b,local)
    for index,material in enumerate(MATERIALS):
        local,b=recipe_for(seed,index*len(families),size,"extended",materials=True)
        yield material,finish_recipe(b,local)

def review(output,seed=729,size=96):
    if type(seed) is not int or type(size) is not int or not 64<=size<=256:
        raise ValueError("invalid review input")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-finish-",dir=output.parent))
    records=[]
    try:
        (stage/"assets").mkdir()
        frozen=[]
        for label,r in cases(729,96):
            actual=digest(legacy_render(r["base"])[1].tobytes())
            if actual!=BASELINE[label]:
                raise ValueError("legacy primitive raster changed: "+label)
            frozen.append({"label":label,"rgba_sha256":actual})
        rows=list(cases(seed,size))
        sheet=Image.new("RGB",(2*(size+90),len(rows)*(size+24)),(36,39,43))
        draw=ImageDraw.Draw(sheet)
        for i,(label,r) in enumerate(rows):
            b=r["base"]; old=legacy_render(b)[1]; new,albedo=render(r)
            if not np.array_equal(old[...,3],new[...,3]):
                raise ValueError("candidate changed silhouette")
            key=digest(json_bytes(r))
            assets={}
            maps={"legacy":encode(old),"candidate":encode(new),"albedo":encode(albedo),**supervision_maps(b)}
            for kind,raw in maps.items():
                rel=f"assets/{key}-{kind}.png"
                (stage/rel).write_bytes(raw); assets[kind]={"path":rel,"sha256":digest(raw)}
            for j,(name,img) in enumerate((("V1",old),("candidate",new))):
                x=j*(size+90); y=i*(size+24)
                draw.text((x+4,y+4),label+" / "+name,fill=(240,240,240))
                im=Image.fromarray(img); sheet.paste(im,(x+42,y+20),im)
            records.append({"label":label,"family":b["formula"],"split":"train","recipe":r,
                            "group_id":digest(json_bytes(b)),"assets":assets,
                            "legacy":metrics(old),"candidate":metrics(new),
                            "geometry_maps":"unchanged_base","alpha_equal":True,**FLAGS})
        sheet.save(stage/"pairs.png")
        report={"schema":REPORT,"generator":__version__,"seed":seed,"size":size,
                "baseline_revision":"e0cfe281ee6cfc454ef8fcc9810978979ccf7da4",
                "baseline_artifact":16453052873,"baseline_verified":frozen,"records":records,
                "pairs_sha256":digest((stage/"pairs.png").read_bytes()),"test_accessed":False,**FLAGS}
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
    a=p.parse_args()
    try:
        r=review(a.output,a.seed,a.size)
        print(json.dumps({k:v for k,v in r.items() if k!="records"}))
    except (ValueError,OSError,TypeError,KeyError) as e:
        p.exit(2,f"primitive finish rejected: {e}\n")

if __name__=="__main__":
    main()
