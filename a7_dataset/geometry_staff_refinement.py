"""Opt-in refinement of lot 018; preserves the original V1 corpus."""
import argparse
import json
from fractions import Fraction
from . import geometry_fantasy_staffs as v1
from . import geometry_smoothing as smooth
from .geometry_inventory_icons import construct as polygon
from .foundation_geometry import canonical,digest,require,FLAGS

SCHEMA="A7_FANTASY_STAFF_REFINEMENT_V2"
FAMILIES=v1.FAMILIES
GRID=v1.GRID
TRAIN_GROUPS=(18001,18002,18003,18004)
SHARP={
    "diamond":(0,), "fork":(0,2,4), "leaf":(0,),
    "star":(0,2,4,7,9), "crown":(0,2,4),
}

def inside_strict(p,vertices):
    """Exact winding number for a simple polygon; boundary is excluded."""
    winding=0
    for a,b in smooth.edges(vertices):
        if smooth.between(a,b,p):
            return False
        turn=smooth.orient(a,b,p)
        if a[1]<=p[1]<b[1] and turn>0:
            winding+=1
        elif b[1]<=p[1]<a[1] and turn<0:
            winding-=1
    return winding!=0

def boundaries_meet(a,b):
    return any(smooth.intersects(p,q,x,y)
               for p,q in smooth.edges(a) for x,y in smooth.edges(b))

def contains(host,detail):
    return all(inside_strict(p,host) for p in detail) and not boundaries_meet(host,detail)

def disjoint(a,b):
    return (not boundaries_meet(a,b)
            and not inside_strict(a[0],b) and not inside_strict(b[0],a))

def part(name,layer,vertices,parent):
    p=polygon(vertices)
    return {"id":name,"layer":layer,"program":p["outline"],
            "area_grid_rational":smooth.rat(Fraction(p["twice_area_grid_squared"],2)),
            "parent":parent}

def construct(crown,shaft,ornament,trims,gem,bands):
    """Compose six validated layers from explicit operands.

    Crown curves are confined to the smoothing corner triangles. A gem
    inside the original polygon and disjoint from those triangles is
    guaranteed to remain inside the rounded silhouette.
    """
    base=v1.construct(crown,shaft,ornament)
    top=polygon(crown)
    bottom=top["bounds_grid"][3]
    require(isinstance(trims,list) and len(trims)==len(crown),"invalid crown trims")
    require(all(f==0 for p,f in zip(crown,trims) if p[1]==bottom),
            "crown contact endpoints must stay sharp")
    rounded=smooth.construct(crown,trims)
    polygon(gem)
    require(contains(crown,gem),"gem outside original crown")
    for i,(p,f) in enumerate(zip(crown,trims)):
        if f:
            tri=[smooth.lerp(p,crown[i-1],Fraction(f,16)),p,
                 smooth.lerp(p,crown[(i+1)%len(crown)],Fraction(f,16))]
            require(disjoint(tri,gem),"gem intersects rounded neighborhood")
    require(isinstance(bands,list) and len(bands)==2,"two bands required")
    overlays=[ornament,*bands]
    for i,overlay in enumerate(overlays):
        polygon(overlay)
        require(contains(shaft,overlay),"detail outside shaft")
        require(all(disjoint(overlay,previous) for previous in overlays[:i]),
                "shaft details overlap")
    parts=[
        part("shaft",0,shaft,None),
        {"id":"crown","layer":1,"program":rounded["program"],
         "area_grid_rational":rounded["result_area_grid_rational"],"parent":None},
        part("ornament",2,ornament,"shaft"),
        part("gem",3,gem,"crown"),
        part("band_upper",4,bands[0],"shaft"),
        part("band_lower",5,bands[1],"shaft"),
    ]
    return {"schema":SCHEMA,"grid":GRID,"parts":parts,
            "contacts":[*base["contacts"],
                        {"first":"gem","second":"crown","kind":"contained_overlay"},
                        {"first":"band_upper","second":"shaft","kind":"contained_overlay"},
                        {"first":"band_lower","second":"shaft","kind":"contained_overlay"}],
            "rounded_corners":rounded["rounded_count"],
            "sharp_corners":rounded["sharp_count"],
            "scope":"decorative_planar_geometry_candidate_no_raster_or_physics"}

def compare(family,group,index):
    """Compare the same training-only V1 identity with opt-in V2 geometry."""
    require(family in FAMILIES and type(group) is int and group in TRAIN_GROUPS
            and type(index) is int and 0<=index<20,"outside refinement training scope")
    baseline=v1.make(family,group,index)
    q=baseline["input"]
    crown,shaft,ornament=(q[k] for k in ("crown_grid","shaft_grid","ornament_grid"))
    shape=baseline["measurements"]["crown_profile"]
    ymin=min(p[1] for p in crown);ymax=max(p[1] for p in crown)
    bottom=[p[0] for p in crown if p[1]==ymax]
    require(len(bottom)==2,"expected crown base")
    trims=[0 if p[1]==ymax or i in SHARP[shape] else 2 for i,p in enumerate(crown)]
    mx=sum(bottom)//2;my=ymax-(ymax-ymin)//5
    rx=(max(bottom)-min(bottom))//5;ry=(ymax-ymin)//20
    gem=[[mx,my-ry],[mx+rx,my],[mx,my+ry],[mx-rx,my]]
    (x,y),(X,_),(_,Y),_=shaft
    a=x+(X-x)//8;b=X-(X-x)//8
    height=Y-y
    def band(start):
        c=y+height*start//24;d=c+height//20
        return [[a,c],[b,c],[b,d],[a,d]]
    bands=[band(2),band(20)]
    inp={**q,"operation":"refine_fantasy_staff_icon","crown_trims":trims,
         "gem_grid":gem,"bands_grid":bands}
    target=construct(crown,shaft,ornament,trims,gem,bands)
    return {"schema":"A7_STAFF_REFINEMENT_COMPARISON_V1",
            "baseline":baseline,"candidate":{"schema":"A7_STAFF_REFINEMENT_SAMPLE_V2",
            "sample_id":digest(canonical({"input":inp,"target":target})),
            "baseline_sample_id":baseline["sample_id"],"input":inp,"target":target,
            "provenance":{"family":family,"seed_group":group,"index":index},
            **FLAGS},"scope":"training_candidate_comparison_not_corpus",**FLAGS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",required=True,choices=FAMILIES)
    p.add_argument("--seed",required=True,type=int)
    p.add_argument("--index",required=True,type=int)
    a=p.parse_args()
    try:
        print(json.dumps(compare(a.family,a.seed,a.index),sort_keys=True))
    except ValueError as e:
        p.exit(2,f"refinement rejected: {e}\n")

if __name__=="__main__":
    main()
