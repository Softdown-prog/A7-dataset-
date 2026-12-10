"""Isolated role-aware finishing of existing original 2D object compositions."""
import argparse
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
from .geometry import OBJECT_SPLITS
from .composition import assemble, validate_object
from .maps import encode, supervision_maps
from .organic_rock import noise
from .quality_review import metrics

SCHEMA="A7_OBJECT_FINISH_RECIPE_V1"
REPORT="A7_OBJECT_FINISH_REVIEW_V1"
PROFILES=("objects","objects-v2","objects-diverse-v1")
FLAGS={"art_approved":False,"training_approved":False}
BASELINE={
"objects/sword":"3df7a3f9998877a2ae40be7e01433fca7ae276c9e48d3a796ba77b4b11efece8",
"objects/shield":"9f9b8936da2612c0cf9a53263b1c892c80386160e90dfd1b9a19b468310a031a",
"objects/tree":"4c8f0c48fec23d82b92f6aaa3b5670bd97e2ef4901f23126c1febb0b7b4f03f3",
"objects/house":"bb66e3b54646abc5f414af8c6a0ff15d0f5f735bce4ea38586e2787023740deb",
"objects-v2/sword":"03f94b7107af0cc40c958f77b3d3f5b8ef74ae0475874b16a75fda509b5c3644",
"objects-v2/shield":"c2c1c78fb3f4054ff731ba1c743a461a45b143883fd1e8d79b553a797fecfea0",
"objects-v2/tree":"91aecc75496c72b9d89f2fc6bea643c085ae43b460add72842c16534c6fd51bc",
"objects-v2/house":"26cb5507b794623f97b5a9f6693f5c756c15cfa8310a8f327cc48c99a6f1bf81",
"objects-diverse-v1/sword":"5d4e1f7148f29952149157898853a4485ea71a4a951287bcb786f11e305716ee",
"objects-diverse-v1/shield":"1e57be4a0d3450f8ead799a3c732dc4db7db0cb497e27661ab61c1955188ec30",
"objects-diverse-v1/tree":"58f72ffd4d4b862d65d5be4d8cbf8b836dc1409a7e5c29a94961696c53ee1d15",
"objects-diverse-v1/house":"fb51ff86cbe69d68b83d6956d0447f5eadbb0d85729bf42b34df9484f7f203d2",
}

def validate(r):
    if not isinstance(r,dict) or set(r)!={"schema","base","texture_seed"} or r["schema"]!=SCHEMA or type(r["texture_seed"]) is not int:
        raise ValueError("invalid object finish")
    b=r["base"]
    if not isinstance(b,dict) or OBJECT_SPLITS.get(b.get("formula"))!="train":
        raise ValueError("finish is restricted to official train objects")
    validate_object(b)
    return r

def finish_recipe(base,seed):
    return validate({"schema":SCHEMA,"base":base,"texture_seed":seed})

def groove(t,width):
    """Smooth periodic seams, evaluated in local part coordinates."""
    d=np.abs((t+.5)%1-.5)
    return np.exp(-(d/width)**2)

def contact(labels,i):
    # Shade the visible lower layer near a higher visible layer, never
    # across the transparent silhouette. No wrap at the canvas border.
    above=(labels>i).astype(float)
    padded=np.pad(above,2)
    n=labels.shape[0]
    field=np.zeros_like(above)
    for dy,dx,w in ((-1,0,1),(1,0,1),(0,-1,1),(0,1,1),
                    (-1,-1,.65),(1,-1,.65),(-1,1,.65),(1,1,.65),
                    (-2,0,.30),(2,0,.30),(0,-2,.30),(0,2,.30)):
        field=np.maximum(field,w*padded[2+dy:2+dy+n,2+dx:2+dx+n])
    return field

def render(r):
    return _render(r)

def _render(r, structural=False):
    r=validate(r); b=r["base"]; n=b["size"]
    _,mask,normals,labels,_=assemble(b)
    axis=(np.arange(n,dtype=float)+.5)*2/n-1
    x,y=np.meshgrid(axis,axis)
    rgba=np.zeros((n,n,4),dtype=np.uint8)
    albedo=np.zeros((n,n,3),dtype=np.uint8)
    for i,part in enumerate(b["parts"],1):
        p=part["primitive"]; role=part["id"]; material=p["material"]["name"]
        vis=labels==i
        a=p["angle"]; cx,cy=p["center"]; xx=x-cx; yy=y-cy
        u=(xx*np.cos(a)+yy*np.sin(a))/p["rx"]
        v=(-xx*np.sin(a)+yy*np.cos(a))/p["ry"]
        seed=int(digest(json_bytes([r["texture_seed"],role]))[:16],16)
        g=random.Random(seed)
        low=noise(u,v,2.2,g); mid=noise(u,v,6,g); fine=noise(u,v,14,g)
        detail=min(1.,n*min(p["rx"],p["ry"])/24)
        pattern=.055*low+.045*mid+.025*fine*detail
        rough=.65
        if b["formula"]=="tree" and role!="trunk" and not (structural and role.startswith("root_")):
            # Replace cloth-like texture on foliage with clusters at different
            # scales. This is albedo-only; crown silhouettes remain geometric.
            clusters=noise(u,v,4.5,g)
            pattern+=.22*clusters+.16*mid+.08*fine*detail
            pattern+=.09*np.clip((clusters-.15)*2,0,1)
            rough=.83
        elif role=="roof":
            row=(v+1)*3.5
            col=(u+1)*3+.5*np.floor(row)
            seams=np.maximum(groove(row,.10),.8*groove(col,.10))
            pattern+=detail*(.09*np.cos(2*np.pi*col)-.23*seams+.07*mid)
            rough=.75
        elif role=="walls" or (structural and role in ("walls_side","chimney")):
            row=(v+1)*4
            col=(u+1)*3+.5*np.floor(row)
            mortar=np.maximum(groove(row,.09),groove(col,.09))
            pattern+=detail*(-.22*mortar+.09*mid)
            rough=.85
        elif role.startswith("window"):
            mullion=np.maximum(np.exp(-(u/.12)**2),np.exp(-(v/.10)**2))
            pattern+=detail*(-.22*mullion+.10*np.clip(-v,0,1))
            rough=.30
        elif role in ("face","door","trunk") or material=="wood":
            boards=(u+1)*(2.5 if role=="face" else 1.5)
            fibers=np.sin(22*(u+.07*low)+1.5*mid)
            pattern+=detail*(.09*fibers+.10*mid)
            if role in ("face","door"):
                pattern-=.25*detail*groove(boards,.075)
            if role=="trunk":
                pattern-=.13*detail*groove((u+.08*low)*3,.09)
            rough=.69
        elif role=="grip":
            pattern+=detail*(.08*mid-.24*groove((v+.12*u)*3.5,.11))
            rough=.72
        elif material=="metal":
            brushed=noise(u*3,v*.35,7,g)
            pattern+=.045*brushed*detail
            if role=="blade":
                pattern+=detail*(.13*np.exp(-(u/.22)**2)-.06*np.abs(u))
            rough=.24
        rgb=np.clip(np.asarray(p["color"],dtype=float)*(1+pattern[...,None]),0,255)
        albedo[vis]=np.rint(rgb[vis]).astype(np.uint8)
        light=np.asarray(p["light"]); half=light+np.array([0.,0.,1.])
        half/=np.linalg.norm(half)
        diffuse=np.clip(normals@light,0,1)
        spec=np.clip(normals@half,0,1)**(8+54*(1-rough)**2)*p["specular"]*(1-.60*rough)
        illumination=np.clip(p["ambient"]+(1-p["ambient"])*diffuse+.04*(1-normals[...,2]),0,1)
        shadow=1-.16*contact(labels,i)
        shaded=np.clip((rgb*illumination[...,None]+spec[...,None]*255)*shadow[...,None],0,255)
        rgba[vis,:3]=np.rint(shaded[vis]).astype(np.uint8)
        rgba[vis,3]=255
    if not np.array_equal(rgba[...,3]>0,mask):
        raise ValueError("object silhouette changed")
    return rgba,albedo

def cases(seed,size):
    for profile in PROFILES:
        for index,(family,split) in enumerate(OBJECT_SPLITS.items()):
            if split=="train":
                local,b=recipe_for(seed,index,size,profile)
                yield profile+"/"+family,finish_recipe(b,local)

def review(output,seed=729,size=96):
    if type(seed) is not int or type(size) is not int or not 64<=size<=256:
        raise ValueError("invalid review configuration")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-object-finish-",dir=output.parent))
    records=[]; frozen=[]
    try:
        (stage/"assets").mkdir()
        for label,r in cases(729,96):
            actual=digest(assemble(r["base"],shaded=True)[4].tobytes())
            if actual!=BASELINE[label]:
                raise ValueError("legacy object raster changed: "+label)
            frozen.append({"label":label,"rgba_sha256":actual})
        rows=list(cases(seed,size))
        cell_w=max(205,size+20); cell_h=size+24
        sheet=Image.new("RGB",(2*cell_w,len(rows)*cell_h),(36,39,43))
        draw=ImageDraw.Draw(sheet)
        for j,(label,r) in enumerate(rows):
            b=r["base"]; old=assemble(b,shaded=True)[4]; new,albedo=render(r)
            if not np.array_equal(old[...,3],new[...,3]):
                raise ValueError("candidate changed silhouette")
            key=digest(json_bytes(r)); assets={}
            for kind,raw in {"legacy":encode(old),"candidate":encode(new),
                             "albedo":encode(albedo),**supervision_maps(b)}.items():
                rel=f"assets/{key}-{kind}.png"
                (stage/rel).write_bytes(raw)
                assets[kind]={"path":rel,"sha256":digest(raw)}
            for col,(name,img) in enumerate((("V1",old),("candidate",new))):
                x=col*cell_w; y=j*cell_h
                draw.text((x+4,y+3),label+" / "+name,fill=(240,240,240))
                p=Image.fromarray(img); sheet.paste(p,(x+(cell_w-size)//2,y+20),p)
            records.append({"label":label,"family":b["formula"],"split":"train","recipe":r,
                            "group_id":digest(json_bytes(b)),"assets":assets,
                            "legacy":metrics(old),"candidate":metrics(new),
                            "geometry_maps":"unchanged_base","alpha_equal":True,**FLAGS})
        sheet.save(stage/"pairs.png")
        report={"schema":REPORT,"generator":__version__,"seed":seed,"size":size,
                "baseline_revision":"3628d6be3ebcc65ef91fcf19f6b8f2c27e7acddb",
                "baseline_artifact":16456575940,"baseline_verified":frozen,"records":records,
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
        p.exit(2,f"object finish rejected: {e}\n")

if __name__=="__main__":
    main()
