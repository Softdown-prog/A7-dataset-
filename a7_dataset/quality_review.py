"""Train-family-only visual review matrix; no model training or test-family tuning."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
import numpy as np
from PIL import Image, ImageDraw
from . import __version__, anatomy
from .batch import recipe_for, digest, json_bytes
from .geometry import PROFILES as GEOMETRY
from .materials import MATERIALS
from .render import render
from .maps import encode
from .organic_batch import PROFILES

SCHEMA="A7_GEOMETRY_QUALITY_REVIEW_V1"
# Real decoded RGBA hashes from train-only CI artifacts at V0.8.0.
BASELINE=(
    ("wood-v1","branch_curved",4832819926110995723,"10c33246b663d5350e92bf0c2aa4c9e043063fc20522e5860224cdc784ec3bb8"),
    ("wood-v1","stump_radial",14147810151528523104,"82cf5fb54b100fbdd08de89505b3d13f10394a9ef8cc0060a0f3be557dbfac2d"),
    ("foliage-v1","rosette_cluster",462602050052579813,"b67bc4a7a1116b09cfbafeb9751525bc655b2d04af381af8486ac65a1eb6dec6"),
    ("foliage-v1","rounded_shrub",6854388608484209704,"6544910f4be6e04227847f6fb7959aec79ac64dd546794510fa5c7dae4a25762"),
    ("rock-v1","weathered_oval",11434085174306269647,"4bac8c1c5585092ec8854c5b73f17c2a3610b2dd481dbf6db7d139c0373f4e19"),
    ("rock-v1","moss_cluster",6178426351598828628,"5aa797bbaf3efb1080673146dfc42182e35e791a26d1ac9eeaed494781993fff"),
)
def metrics(rgba):
    mask=rgba[...,3]>0
    if not mask.any():
        raise ValueError("empty quality review sprite")
    if mask[[0,-1],:].any() or mask[:,[0,-1]].any():
        raise ValueError("clipped quality review sprite")
    y,x=np.where(mask)
    rgb=rgba[mask,:3].astype(float)
    # Local variation excludes the silhouette edge; it is diagnostic, not quality ranking.
    image=rgba[...,:3].astype(float)
    dx=mask[:,1:]&mask[:,:-1]; dy=mask[1:,:]&mask[:-1,:]
    differences=np.concatenate((np.abs(image[:,1:]-image[:,:-1])[dx].ravel(),
                                np.abs(image[1:,:]-image[:-1,:])[dy].ravel()))
    return {"foreground_pixels":int(mask.sum()),"bounds":[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)],
            "rgb_std":round(float(rgb.std(axis=0).mean()),4),
            "interior_rgb_gradient":round(float(differences.mean()),4) if differences.size else None,
            "rgba_sha256":digest(rgba.tobytes())}

def regression():
    records=[]
    for profile,family,seed,expected in BASELINE:
        m=PROFILES[profile]
        image=m.render(m.recipe_for(family,seed,96))["image"]
        actual=digest(image.tobytes())
        if actual!=expected:
            raise ValueError("legacy raster changed: "+profile+"/"+family)
        records.append({"profile":profile,"family":family,"seed":seed,"rgba_sha256":actual})
    return records

def review(output,seed=729,size=96):
    if type(seed) is not int or type(size) is not int or not 64<=size<=256:
        raise ValueError("invalid review condition")
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-quality-",dir=output.parent))
    records=[]; sheets={}
    def add(category,profile,family,label,recipe,rgba):
        key=digest(json_bytes([category,profile,family,label,recipe]))
        data=encode(rgba)
        path=f"images/{key}.png"
        (stage/path).write_bytes(data)
        records.append({"category":category,"profile":profile,"family":family,"label":label,
                        "recipe":recipe,"image":path,"png_sha256":digest(data),**metrics(rgba)})
        sheets.setdefault(category,[]).append((label,rgba))
    try:
        (stage/"images").mkdir()
        frozen=regression()
        for profile in ("classic","extended","objects","objects-v2","objects-diverse-v1"):
            families=GEOMETRY[profile]
            for index,family in enumerate(families):
                if families[family]!="train":
                    continue
                _,r=recipe_for(seed,index,size,profile)
                add("primitives" if profile in ("classic","extended") else "objects",
                    profile,family,profile+"/"+family,r,render(r)[1])
        families=GEOMETRY["extended"]
        for k,material in enumerate(MATERIALS):
            index=k*len(families) # ellipsoid, the first train family
            _,r=recipe_for(seed,index,size,"extended",materials=True)
            add("materials","extended","ellipsoid",material,r,render(r)[1])
        for family,split in anatomy.FAMILIES.items():
            if split!="train":
                continue
            r=anatomy.generate_recipe(family,seed,size)
            add("anatomy","anatomy-v1",family,family,r,anatomy.assemble(r,shaded=True)[4])
        for profile in ("surface-v1","wood-v1","foliage-v1","rock-v1"):
            m=PROFILES[profile]
            for family,split in m.FAMILIES.items():
                if split!="train":
                    continue
                r=m.recipe_for(family,seed,size)
                add("organic",profile,family,profile+"/"+family,r,m.render(r)["image"])
                if profile in ("wood-v1","foliage-v1"):
                    candidate=profile[:-1]+"2"
                    mod=PROFILES[candidate]
                    r=mod.recipe_for(family,seed,size)
                    add("organic",candidate,family,candidate+"/"+family,r,mod.render(r)["image"])
        # Paired exact historical seeds, no selection by candidate scores.
        for profile,family,local,_ in BASELINE:
            if profile=="rock-v1":
                continue
            for p in (profile,profile[:-1]+"2"):
                mod=PROFILES[p]; r=mod.recipe_for(family,local,96)
                add("paired",p,family,p+"/"+family,r,mod.render(r)["image"])
        receipts={}
        for category,items in sheets.items():
            tile=max(im.shape[0] for _,im in items); cols=min(4,len(items))
            cell_w=max(180,tile+12); cell_h=tile+25
            sheet=Image.new("RGB",(cols*cell_w,((len(items)+cols-1)//cols)*cell_h),(36,39,43))
            draw=ImageDraw.Draw(sheet)
            for j,(label,im) in enumerate(items):
                x=(j%cols)*cell_w; y=(j//cols)*cell_h
                draw.text((x+4,y+3),label,fill=(235,235,235))
                p=Image.fromarray(im)
                sheet.paste(p,(x+(cell_w-p.width)//2,y+20),p)
            path=category+".png"; sheet.save(stage/path)
            receipts[category]={"path":path,"count":len(items),"sha256":digest((stage/path).read_bytes())}
        report={"schema":SCHEMA,"generator":__version__,"seed":seed,"size":size,
                "baseline_revision":"887f03f0b868ffcd46a42c69f5bc82c488b8119f",
                "legacy_rasters_verified":frozen,"selection":"official_train_families_only",
                "test_accessed":False,"art_approved":False,"training_approved":False,
                "sheets":receipts,"records":records}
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
        p.exit(2,f"quality review rejected: {e}\n")

if __name__=="__main__":
    main()
