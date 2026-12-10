"""Review-only frontal anatomy refinement: original 16-role topology, new raster maps."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import random
import shutil
import tempfile
import numpy as np
from PIL import Image, ImageDraw
from . import __version__, anatomy
from .batch import digest, json_bytes
from .render import fields
from .maps import encode
from .organic_rock import noise
from .object_finish import contact
from .quality_review import metrics

SCHEMA="A7_ANATOMY_FINISH_RECIPE_V1"
REPORT="A7_ANATOMY_FINISH_REVIEW_V1"
FAMILIES=tuple(f for f,s in anatomy.FAMILIES.items() if s=="train")
FLAGS={"art_approved":False,"training_approved":False}
BASELINE={
    "balanced":"0094d433499af019adeb95a15227ec90be49db20a69c3330556bc85736d441d5",
    "slender":"162b83aa177c1350ff563eb9df08f975a57193ab34b7317a1a2c1f9876ad1f62",
    "sturdy":"faf1ab51a58d4d07b445e1d01d3a7c05751905d368621fc01350aa1794bc1e7e",
}
# Deliberately modest changes to support; retain joint pivots, centers,
# rotations and lengths. Explicitly not a skeletal retarget or IK.
RADII={"torso":(1.035,1.),"pelvis":(1.,1.),"neck":(1.,1.),
       "head":(1.025,1.),"upper_arm":(1.075,1.),"forearm":(1.025,1.),
       "hand":(1.10,1.),"thigh":(1.04,1.),"shin":(1.055,1.),
       "foot":(1.10,1.)}

def role_name(role):
    return role.split("_",1)[1] if role.startswith(("left_","right_")) else role

def recipe_for(family,seed,size=96):
    return validate({"schema":SCHEMA,"family":family,"seed":seed,"size":size})

def validate(r):
    if (not isinstance(r,dict) or set(r)!={"schema","family","seed","size"}
            or r["schema"]!=SCHEMA or r["family"] not in FAMILIES
            or type(r["seed"]) is not int or type(r["size"]) is not int
            or not 64<=r["size"]<=256):
        raise ValueError("invalid train-only anatomy finish")
    return r

def resolve(r):
    r=validate(r)
    base=anatomy.generate_recipe(r["family"],r["seed"],r["size"])
    candidate=deepcopy(base)
    for part in candidate["parts"]:
        p=part["primitive"]
        rx,ry=RADII[role_name(part["id"])]
        p["rx"]*=rx; p["ry"]*=ry
    masks={part["id"]:fields(part["primitive"])[1] for part in candidate["parts"]}
    candidate["joints"]=[{"parent":part["parent"],"child":part["id"],
                         "pixel":anatomy._contact(part["anchor"],masks[part["parent"]],masks[part["id"]])}
                         for part in candidate["parts"] if part["parent"] is not None]
    anatomy.assemble(candidate)
    return base,candidate

def bump(u,v,cx,cy,rx,ry):
    return np.exp(-((u-cx)/rx)**2-((v-cy)/ry)**2)

def render_geometry(candidate,seed):
    h,mask,normal,labels,_=anatomy.assemble(candidate)
    n=candidate["size"]
    axis=(np.arange(n,dtype=float)+.5)*2/n-1
    x,y=np.meshgrid(axis,axis)
    rgba=np.zeros((n,n,4),dtype=np.uint8)
    albedo=np.zeros((n,n,3),dtype=np.uint8)
    light=np.asarray(candidate["light"])
    diffuse=np.clip(normal@light,0,1)
    half=light+np.array([0.,0.,1.]); half/=np.linalg.norm(half)
    for i,part in enumerate(candidate["parts"],1):
        p=part["primitive"]; role=role_name(part["id"]); vis=labels==i
        cx,cy=p["center"]; a=p["angle"]
        u=((x-cx)*np.cos(a)+(y-cy)*np.sin(a))/p["rx"]
        v=(-(x-cx)*np.sin(a)+(y-cy)*np.cos(a))/p["ry"]
        local=int(digest(json_bytes([seed,part["id"]]))[:16],16)
        g=random.Random(local)
        low=noise(u,v,2.2,g); mid=noise(u,v,5,g)
        detail=min(1.,n*min(p["rx"],p["ry"])/9)
        pattern=.045*low+.035*mid*detail
        rough=.68
        if role=="head":
            # Frontal features are bounded albedo accents, not extra bones.
            eyes=bump(u,v,-.34,-.12,.17,.13)+bump(u,v,.34,-.12,.17,.13)
            brows=bump(u,v,-.34,-.30,.25,.07)+bump(u,v,.34,-.30,.25,.07)
            nose=bump(u,v,0.,.13,.14,.25)
            mouth=bump(u,v,0.,.40,.29,.07)
            cheeks=bump(u,v,-.58,.25,.25,.27)+bump(u,v,.58,.25,.25,.27)
            pattern+=detail*(-.58*eyes-.19*brows+.14*nose-.32*mouth+.06*cheeks)
            rough=.58
        elif role=="neck":
            pattern-=.13*detail*bump(u,v,0.,-.6,.7,.35)
        elif role=="hand":
            # Palm and thumb-side crease; no claim of individual finger geometry.
            sign=1 if part["id"].startswith("left_") else -1
            pattern+=detail*(.10*bump(u,v,sign*.42,.15,.26,.50)
                             -.15*bump(u,v,sign*.20,.38,.12,.42))
        elif role=="foot":
            pattern+=detail*(-.20*np.exp(-((v-.60)/.16)**2)
                             +.12*bump(u,v,0.,-.03,.68,.44))
            rough=.56
        elif role=="torso":
            pattern+=detail*(-.18*np.exp(-((v+.75)/.13)**2)*np.exp(-(u/.7)**2)
                             -.10*np.exp(-((v-.72)/.12)**2)
                             +.08*bump(u,v,-.35,-.12,.34,.5)
                             +.08*bump(u,v,.35,-.12,.34,.5))
        elif role in ("thigh","shin","upper_arm","pelvis"):
            pattern+=detail*(.07*np.cos(5*v+2*low)-.09*np.exp(-((v-.75)/.13)**2))
        rgb=np.clip(np.asarray(p["color"],dtype=float)*(1+pattern[...,None]),0,255)
        albedo[vis]=np.rint(rgb[vis]).astype(np.uint8)
        spec=np.clip(normal@half,0,1)**(8+54*(1-rough)**2)*p["specular"]*(1-.6*rough)
        illumination=np.clip(p["ambient"]+(1-p["ambient"])*diffuse+.035*(1-normal[...,2]),0,1)
        shadow=1-.12*contact(labels,i)
        shaded=np.clip((rgb*illumination[...,None]+255*spec[...,None])*shadow[...,None],0,255)
        rgba[vis,:3]=np.rint(shaded[vis]).astype(np.uint8)
        rgba[vis,3]=255
    depth=np.zeros(mask.shape,dtype=np.uint16)
    depth[mask]=np.rint(np.clip(h[mask],0,1)*65535).astype(np.uint16)
    normals=np.zeros_like(rgba)
    normals[mask,:3]=np.rint(np.clip((normal[mask]+1)*127.5,0,255)).astype(np.uint8)
    normals[mask,3]=255
    return {"image":rgba,"mask":mask.astype(np.uint8)*255,"depth":depth,
            "normal":normals,"parts":labels,"albedo":albedo}

def render(r):
    _,candidate=resolve(r)
    return render_geometry(candidate,r["seed"])

def review(output,seeds=(729,730,731),size=96):
    seeds=tuple(seeds)
    if not seeds or any(type(s) is not int for s in seeds) or len(set(seeds))!=len(seeds):
        raise ValueError("invalid review seeds")
    recipe_for(FAMILIES[0],seeds[0],size)
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".a7-anatomy-finish-",dir=output.parent))
    records=[]; frozen=[]
    try:
        (stage/"assets").mkdir()
        for family in FAMILIES:
            old=anatomy.assemble(anatomy.generate_recipe(family,729,96),shaded=True)[4]
            actual=digest(old.tobytes())
            if actual!=BASELINE[family]:
                raise ValueError("legacy anatomy raster changed: "+family)
            frozen.append({"family":family,"rgba_sha256":actual})
        cell=max(170,size+20); cell_h=size+25
        sheet=Image.new("RGB",(cell*2,cell_h*len(seeds)*len(FAMILIES)),(36,39,43))
        draw=ImageDraw.Draw(sheet)
        for seed in seeds:
            for family in FAMILIES:
                r=recipe_for(family,seed,size); base,candidate=resolve(r)
                old=anatomy.assemble(base,shaded=True)[4]
                arrays=render_geometry(candidate,seed); new=arrays["image"]
                om,nm=old[...,3]>0,new[...,3]>0
                if not np.array_equal(nm,arrays["mask"]>0):
                    raise ValueError("candidate supervision mismatch")
                key=digest(json_bytes(r)); assets={}
                for kind,img in {"legacy":old,**arrays}.items():
                    raw=encode(img); rel=f"assets/{key}-{kind}.png"
                    (stage/rel).write_bytes(raw); assets[kind]={"path":rel,"sha256":digest(raw)}
                for col,(name,img) in enumerate((("legacy",old),("candidate",new))):
                    x=col*cell; y=len(records)*cell_h
                    draw.text((x+4,y+3),f"{family} {seed} / {name}",fill=(240,240,240))
                    p=Image.fromarray(img); sheet.paste(p,(x+(cell-size)//2,y+20),p)
                records.append({"recipe":r,"split":"train","group_id":digest(json_bytes(base)),
                                "base_geometry":base,"candidate_geometry":candidate,
                                "assets":assets,"legacy":metrics(old),"candidate":metrics(new),
                                "support_iou":round(float((om&nm).sum()/(om|nm).sum()),6),
                                "geometry_maps":"candidate_recomputed","joint_count":len(candidate["joints"]),
                                "visible_parts":[{"id":p["id"],"pixels":int((arrays["parts"]==i).sum())}
                                                 for i,p in enumerate(candidate["parts"],1)],**FLAGS})
        sheet.save(stage/"pairs.png")
        report={"schema":REPORT,"generator":__version__,"size":size,"seeds":list(seeds),
                "baseline_revision":"74da604afc77bb4708174c08c06b19545fe97cf4",
                "baseline_artifact":16456178215,"baseline_verified":frozen,"records":records,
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
        r=review(a.output,a.seeds,a.size)
        print(json.dumps({k:v for k,v in r.items() if k!="records"}))
    except (ValueError,OSError,TypeError,KeyError) as e:
        p.exit(2,f"anatomy review rejected: {e}\n")

if __name__=="__main__":
    main()
