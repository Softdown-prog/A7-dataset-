"""Original deterministic composition augmentation, separate from legacy schedules.

Only the synthetic generator chooses and validates proposals. Inference never
imports this module to repair a model prediction.
"""
import math
import random
import numpy as np
from .composition import assemble
from .geometry import surface
from .structures import variant_recipe

PROFILE = "objects-diverse-v1"
LAYOUTS = ("full", "reduced")
OPTIONAL_LEAF = {"sword":"pommel", "shield":"boss", "tree":"right",
                 "house":"window_left", "chest":"lock", "tower":"window"}
# Alternative analytic surfaces for leaf roles; all use the existing renderer.
LEAF_SHAPES = {"sword":("ellipsoid","diamond"), "shield":("ellipsoid","diamond"),
               "tree":("ellipsoid","scallop"), "house":("bevel","ellipsoid"),
               "chest":("bevel","ellipsoid"), "tower":("capsule","ellipsoid")}

def contact_landmarks(recipe):
    surfaces = {p["id"]:surface(p["primitive"]) for p in recipe["parts"]}
    sockets=[]
    for part in recipe["parts"][1:]:
        parent,child=part["parent"],part["id"]
        ph,pm=surfaces[parent]
        ch,cm=surfaces[child]
        shared=pm&cm
        if not shared.any():
            raise ValueError("disconnected synthetic proposal")
        y,x=np.unravel_index(int(np.argmax(np.where(shared,np.minimum(ph,ch),-1.))),shared.shape)
        sockets.append({"parent":parent,"child":child,"pixel":[int(x),int(y)]})
    return sockets

def diverse_recipe(family,seed,size,variant,layout):
    if layout not in LAYOUTS:
        raise ValueError("unknown diverse layout")
    rng=random.Random(seed)
    # Finite rejection sampling for a single synthetic example, never a
    # fallback to an old recipe. Preserve the requested layout on every attempt.
    for _ in range(32):
        try:
            recipe=variant_recipe(family,rng.getrandbits(64),size,variant)
            leaf=OPTIONAL_LEAF[family]
            if layout=="reduced":
                if any(p["parent"]==leaf for p in recipe["parts"]):
                    raise ValueError("optional role is not a leaf")
                recipe["parts"]=[p for p in recipe["parts"] if p["id"]!=leaf]
            else:
                part=next(p for p in recipe["parts"] if p["id"]==leaf)
                part["primitive"]["formula"]=rng.choice(LEAF_SHAPES[family])
            # Rotate the complete composition and vary its silhouette and
            # individual local proportions. Contact labels are derived anew.
            angle=rng.uniform(-.14,.14)
            c,s=math.cos(angle),math.sin(angle)
            scale=rng.uniform(.81,.98)
            ox,oy=rng.uniform(-.025,.025),rng.uniform(-.025,.025)
            az=rng.uniform(-math.pi,math.pi)
            el=rng.uniform(.55,1.15)
            light=[math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el)]
            recipe["light"]=light
            for part in recipe["parts"]:
                p=part["primitive"]
                x,y=p["center"]
                p["center"]=[scale*(c*x-s*y)+ox+rng.uniform(-.018,.018),
                             scale*(s*x+c*y)+oy+rng.uniform(-.018,.018)]
                p["rx"]*=scale*rng.uniform(.92,1.08)
                p["ry"]*=scale*rng.uniform(.92,1.08)
                p["angle"]+=angle+rng.uniform(-.035,.035)
                p["depth"]*=rng.uniform(.85,1.15)
                p["light"]=light
            recipe["sockets"]=contact_landmarks(recipe)
            assemble(recipe)
            return recipe
        except ValueError:
            continue
    raise ValueError("no valid diverse object proposal for requested family/variant/layout")
