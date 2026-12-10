"""Paired original rock refinements; review-only, no changes to rock-v1."""
import argparse
import json
import random
from pathlib import Path
import shutil
import tempfile
import numpy as np
from PIL import Image, ImageDraw
from . import __version__, organic_rock as legacy
from .batch import digest, json_bytes
from .maps import encode
from .quality_review import metrics, BASELINE

SCHEMA="A7_ROCK_FINISH_RECIPE_V1"
REPORT="A7_ROCK_FINISH_REVIEW_V1"
FAMILIES=tuple(f for f,s in legacy.FAMILIES.items() if s=="train")
FLAGS={"art_approved":False,"training_approved":False}

def validate(r):
    if not isinstance(r,dict) or set(r)!={"schema","base"} or r["schema"]!=SCHEMA:
        raise ValueError("invalid rock finish recipe")
    b=legacy.validate(r["base"])
    if b["family"] not in FAMILIES:
        raise ValueError("reserved rock family")
    return r

def recipe_for(family,seed,size=96):
    if family not in FAMILIES:
        raise ValueError("reserved rock family")
    return validate({"schema":SCHEMA,"base":legacy.recipe_for(family,seed,size)})

def cavity(height,mask):
    # Compare local support with its immediate neighbours. Exclude background
    # and never wrap across the edge; this is a relief diagnostic, not AO ray tracing.
    n=height.shape[0]
    h=np.pad(height,2)
    m=np.pad(mask,2)
    total=np.zeros_like(height); weights=np.zeros_like(height)
    for dy,dx,w in ((-1,0,1),(1,0,1),(0,-1,1),(0,1,1),
                    (-2,0,.5),(2,0,.5),(0,-2,.5),(0,2,.5),
                    (-1,-1,.7),(-1,1,.7),(1,-1,.7),(1,1,.7)):
        valid=m[2+dy:2+dy+n,2+dx:2+dx+n]
        total+=w*h[2+dy:2+dy+n,2+dx:2+dx+n]*valid
        weights+=w*valid
    mean=np.divide(total,weights,out=height.copy(),where=weights>0)
    return np.where(mask,np.clip((mean-height)*7,0,1),0)

def render(r):
    b=validate(r)["base"]; n=b["size"]
    old_h,mask,_,_,_,old_blend=legacy.fields(b)
    axis=(np.arange(n,dtype=float)+.5)*2/n-1
    x,y=np.meshgrid(axis,axis); a=b["angle"]
    u=(x*np.cos(a)+y*np.sin(a))/b["rx"]
    v=(-x*np.sin(a)+y*np.cos(a))/b["ry"]
    g=random.Random(b["seed"]^0xA7F084)
    phase=g.uniform(-np.pi,np.pi)
    low=legacy.noise(u,v,2.3,g); mid=legacy.noise(u,v,5.6,g)
    grain=legacy.noise(u,v,12,g); fine=legacy.noise(u,v,23,g)*min(1.,n/160)
    theta=np.arctan2(v,u)
    # Broad angular planes plus two warped, tapering fissures.
    radial=np.hypot(u,v)
    facet=np.cos(4*theta+phase+.55*low)
    flank=np.cos(7*theta-2*phase+.25*mid)
    envelope=np.clip(old_h/b["depth"],0,1)
    seam1=np.exp(-((u+.28*v+.12*low)/.070)**2)*np.clip(1-.6*np.abs(v),0,1)
    seam2=np.exp(-((v-.31*u+.10*mid-.25)/.045)**2)*legacy.smooth((u+.15)/.65)
    fracture=np.maximum(seam1,.65*seam2)
    rough=b["roughness"]
    relief=envelope*(rough*(.11*facet*radial+.07*flank*radial+.07*mid+.035*grain-.16*fracture))
    # Retain original support; reconstruct new height and normals after relief.
    stone_h=np.where(mask,np.clip(old_h/b["depth"]-
                b["moss_relief"]*old_blend*.75*envelope+relief,0,1),0.)
    hollows=cavity(stone_h,mask)
    patch=.48*low+.23*mid+.13*grain+.06*fine+.15*stone_h+.24*hollows+.10*fracture
    coverage=b["moss_coverage"]
    if coverage==0:
        blend=np.zeros_like(x)
    elif coverage==1:
        blend=mask.astype(float)
    else:
        threshold=float(np.quantile(patch[mask],1-coverage))
        blend=legacy.smooth(.5+(patch-threshold)/(2*b["edge_softness"]))*mask
    # Moss clumps add very small support-relative height, not extra geometry outside the rock.
    tuft=np.clip(.72+.22*grain+.12*fine,.4,1.)
    height=np.where(mask,np.clip(stone_h+b["moss_relief"]*blend*envelope*tuft,0,1)*b["depth"],0.)
    dy,dx=np.gradient(height,2/n,2/n)
    normals=np.stack((-dx,-dy,np.ones_like(height)),axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    stone=np.asarray(b["stone"])*(1+rough*(.15*low+.18*mid+.19*grain+.09*fine-.29*fracture)[...,None])
    moss=np.asarray(b["moss"])*(1+(.13*low+.18*mid+.26*grain+.12*fine)[...,None])
    albedo=np.clip(stone*(1-blend[...,None])+moss*blend[...,None],0,255)
    albedo[~mask]=0
    shade=b["ambient"]+(1-b["ambient"])*np.clip(normals@np.asarray(b["light"]),0,1)
    local_shadow=1-.18*cavity(height/b["depth"],mask)
    rgba=np.zeros((*mask.shape,4),dtype=np.uint8)
    rgba[mask,:3]=np.rint(np.clip(albedo*(shade*local_shadow)[...,None],0,255)).astype(np.uint8)[mask]
    rgba[mask,3]=255
    normal=np.zeros_like(rgba)
    normal[mask,:3]=np.rint(np.clip((normals[mask]+1)*127.5,0,255)).astype(np.uint8)
    normal[mask,3]=255
    labels=np.where(mask,np.where(blend>=.5,2,1),0).astype(np.uint8)
    return {"image":rgba,"mask":mask.astype(np.uint8)*255,
            "depth":np.rint(height/b["depth"]*65535).astype(np.uint16),
            "normal":normal,"materials":labels,"albedo":np.rint(albedo).astype(np.uint8),
            "blend":np.rint(blend*255).astype(np.uint8)}

def review(output,seeds=(729,730,731),size=96):
    seeds=tuple(seeds)
    if not seeds or any(type(s) is not int for s in seeds) or len(set(seeds))!=len(seeds):
        raise ValueError("invalid seeds")
    recipe_for(FAMILIES[0],seeds[0],size)
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-rock-finish-",dir=output.parent))
    try:
        (stage/"assets").mkdir()
        frozen=[]
        for profile,family,seed,expected in BASELINE:
            if profile!="rock-v1":
                continue
            actual=digest(legacy.render(legacy.recipe_for(family,seed,96))["image"].tobytes())
            if actual!=expected:
                raise ValueError("legacy rock changed")
            frozen.append({"family":family,"seed":seed,"rgba_sha256":actual})
        records=[]
        cell=max(175,size+20); cell_h=size+24
        sheet=Image.new("RGB",(2*cell,len(seeds)*len(FAMILIES)*cell_h),(36,39,43))
        draw=ImageDraw.Draw(sheet)
        for seed in seeds:
            for family in FAMILIES:
                r=recipe_for(family,seed,size); old=legacy.render(r["base"]); new=render(r)
                if not np.array_equal(old["mask"],new["mask"]):
                    raise ValueError("rock support changed")
                key=digest(json_bytes(r)); assets={}
                for kind,array in {"legacy":old["image"],**new}.items():
                    raw=encode(array); rel=f"assets/{key}-{kind}.png"
                    (stage/rel).write_bytes(raw); assets[kind]={"path":rel,"sha256":digest(raw)}
                for col,(label,image) in enumerate((("V1",old["image"]),("candidate",new["image"]))):
                    x=col*cell; y=len(records)*cell_h
                    draw.text((x+4,y+3),f"{family} {seed} / {label}",fill=(240,240,240))
                    p=Image.fromarray(image); sheet.paste(p,(x+(cell-size)//2,y+20),p)
                mask=new["mask"]>0
                records.append({"recipe":r,"split":"train","group_id":digest(json_bytes(r["base"])),
                                "assets":assets,"legacy":metrics(old["image"]),"candidate":metrics(new["image"]),
                                "alpha_equal":True,"geometry_maps":"candidate_recomputed",
                                "legacy_moss_mean":round(float(old["blend"][mask].mean()/255),6),
                                "candidate_moss_mean":round(float(new["blend"][mask].mean()/255),6),**FLAGS})
        sheet.save(stage/"pairs.png")
        report={"schema":REPORT,"generator":__version__,"size":size,"seeds":list(seeds),
                "baseline_revision":"738c41d4a6ae98f288cc4b4b3c265a95a30ac0e1",
                "baseline_artifact":16457007013,"baseline_verified":frozen,"records":records,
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
    p.add_argument("--seeds",nargs="+",type=int,default=[729,730,731])
    p.add_argument("--size",type=int,default=96)
    a=p.parse_args()
    try:
        result=review(a.output,a.seeds,a.size)
        print(json.dumps({k:v for k,v in result.items() if k!="records"}))
    except (ValueError,OSError,KeyError,TypeError) as e:
        p.exit(2,f"rock finish rejected: {e}\n")

if __name__=="__main__":
    main()
