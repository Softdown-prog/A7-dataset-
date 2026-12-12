"""Compose independently extruded foundation parts in a shared native scene.

This is a multi-solid assembly, not a volumetric union or collision solver.
"""
from copy import deepcopy
import re

from . import foundation_extrusion as extrusion
from . import foundation_extrusion_preview as projection
from . import foundation_geometry as foundation
from .canvas_geometry import fields, number, require
from .volume_engine.volumetric import mesh
from .volume_engine.volume_validation import validate_metadata
from .volume_engine.volume_boolean_prism import RESOLUTIONS

CONTRACT="A7_FOUNDATION_ASSEMBLY_V1"
PREVIEW="A7_FOUNDATION_ASSEMBLY_PREVIEW_V1"
MAX_PARTS=256
TRIANGLE_BUDGET=300_000
PART_FIELDS=("id","depth_center","source")


def capabilities():
    from . import foundation_appearance_comparison, foundation_appearance_presets
    source=extrusion.capabilities()
    return {"presets":foundation_appearance_presets.capabilities(),
            "comparison":foundation_appearance_comparison.capabilities(),"contract":CONTRACT,"previewContract":PREVIEW,
            "endpoint":"foundation-assembly-preview","recipeContract":"A7_VOLUMETRIC_V1",
            "partFields":list(PART_FIELDS),"sourceFields":[x for x in extrusion.SOURCE_FIELDS if x!="camera"],
            "optionalAssemblyFields":["lighting"],"optionalPartFields":["material_profile"],
            "appearance":{"lighting":{"direction":{"components":3,"range":[-1,1],"nonzero":True},
                                      "ambient":[0,1],"diffuse":[0,1],"specular":[0,1],"shadows":"boolean"},
                          "materialProfile":{"roughness":[0,1],"metallic":[0,1],"emission":[0,1],
                              "texture":["plain","grain","weave","marble","stone"],"frequency":[.1,100],
                              "contrast":[0,.5],"saturation":[0,2],"rimStrength":[0,1],"rimPower":[1,8],
                              "shadowAmbient":[0,1],"toneSteps":[2,16],"mossCoverage":[0,1],"mossColor":"RGB8",
                              "reliefPattern":["grooves","hammered"],"reliefStrength":[0,.5],"reliefFrequency":[.1,100]},
                          "shadowMapResolution":192,"opaqueSurfaces":True},
            "optionalSourceFields":source["optionalSourceFields"],
            "partCountRange":[1,MAX_PARTS],"depthCenterRange":[-20,20],
            "depthExtentLimit":20,"triangleUpperBoundBudget":TRIANGLE_BUDGET,
            "volumeUnion":False,"collisionValidation":False,"persistent":False,
            "directions":list(projection.ORDER),"atlasColumns":2,"atlasRows":2,
            "sizeRange":projection.capabilities()["sizeRange"],
            "supersamples":list(projection.SUPERSAMPLES),
            "maxRasterEdge":projection.capabilities()["maxRasterEdge"]}


def _preflight(data):
    require(isinstance(data,dict) and {"contract","camera","parts"}<=data.keys() and
            not data.keys()-{"contract","camera","parts","lighting"},"invalid assembly fields")
    require(data["contract"]==CONTRACT,"invalid assembly contract")
    parts=data["parts"]
    require(isinstance(parts,list) and 1<=len(parts)<=MAX_PARTS,"invalid assembly part count")
    metadata={"contract":"A7_VOLUMETRIC_V1","materials":{},"camera":data["camera"]}
    if "lighting" in data:
        metadata["lighting"]=data["lighting"]
    profiles={}
    ids=set()
    bound=0
    required=set(extrusion.SOURCE_FIELDS)-{"camera"}
    optional={"region","shape_boolean","mesh_resolution","bevel","bevel_segments","smooth_normals"}
    for i,part in enumerate(parts):
        require(isinstance(part,dict) and set(PART_FIELDS)<=part.keys() and
                not part.keys()-set(PART_FIELDS)-{"material_profile"},"invalid assembly part fields")
        ident=part["id"]
        require(isinstance(ident,str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}",ident)
                and ident not in ids,"invalid or duplicate assembly part id")
        ids.add(ident)
        source=part["source"]
        require(isinstance(source,dict) and required<=source.keys() and
                not source.keys()-required-optional,"invalid assembly part source fields")
        require(not ("region" in source and "shape_boolean" in source) and
                ("shape_boolean" in source)==("mesh_resolution" in source),
                "incompatible assembly part geometry")
        material=f"surface_{i}"
        metadata["materials"][material]=source["color"]
        if "material_profile" in part:
            profiles[material]=part["material_profile"]
        depth=number(part["depth_center"])
        thickness=number(source["thickness"])
        require(0<thickness<=10 and abs(depth)+thickness/2<=20,
                "assembly depth extent exceeds native bounds")
        if "smooth_normals" in source:
            require(source["smooth_normals"] is True and "bevel_segments" in source,
                    "invalid assembly smooth normals")
        segments=source.get("bevel_segments",1)
        if "bevel_segments" in source:
            require("bevel" in source and type(segments) is int and 2<=segments<=8,
                    "invalid assembly bevel segments")
        if "bevel" in source:
            require("region" not in source and "shape_boolean" not in source and
                    0<number(source["bevel"])<thickness/2,"invalid assembly bevel")
            bound+=512*(segments+1)-4
        elif "shape_boolean" in source:
            n=source["mesh_resolution"]
            require(type(n) is int and n in RESOLUTIONS,"invalid boolean mesh resolution")
            bound+=12*n*n
        elif "region" in source:
            bound+=108
        else:
            # Native polygonSolid accepts at most 128 vertices.
            bound+=508
        require(bound<=TRIANGLE_BUDGET,"assembly triangle budget exceeded; no resolution reduced")
    if profiles:
        metadata["materialProfiles"]=profiles
    # Validate all appearance parameters before building any part meshes.
    validate_metadata(metadata)
    return bound


def solve(data):
    bound=_preflight(data)
    recipe={"contract":"A7_VOLUMETRIC_V1","materials":{},
            "camera":deepcopy(data["camera"]),"parts":[]}
    if "lighting" in data:
        recipe["lighting"]=deepcopy(data["lighting"])
    records=[]
    for i,entry in enumerate(data["parts"]):
        try:
            result=extrusion.solve({**deepcopy(entry["source"]),"camera":deepcopy(data["camera"])})
        except ValueError as error:
            raise ValueError(f"assembly part {entry['id']}: {error}") from error
        part=deepcopy(result["recipe"]["parts"][0])
        material=f"surface_{i}"
        part.update(id=entry["id"],material=material)
        depth=entry["depth_center"]
        if depth:
            if part["kind"]=="polygonSolid":
                part["center"]=[0,depth,0]
            else:
                part["depthCenter"]=depth
        recipe["materials"][material]=result["recipe"]["materials"]["surface"]
        if "material_profile" in entry:
            recipe.setdefault("materialProfiles",{})[material]=deepcopy(entry["material_profile"])
        recipe["parts"].append(part)
        records.append({"id":entry["id"],"kind":part["kind"],"depth_center":depth,
                        "program_sha256":result["program_sha256"],
                        "source_sha256":foundation.digest(foundation.canonical(entry)),
                        "metrics":result["metrics"]})
    triangles=mesh(recipe)
    expected=sum(r["metrics"]["triangles"] for r in records)
    require(len(triangles)==expected and expected<=bound,"assembly triangle count mismatch")
    bounds=[[min(p[axis] for _,_,face in triangles for p in face) for axis in range(3)],
            [max(p[axis] for _,_,face in triangles for p in face) for axis in range(3)]]
    return {"contract":CONTRACT,"recipe":recipe,
            "source_sha256":foundation.digest(foundation.canonical(data)),
            "recipe_sha256":foundation.digest(foundation.canonical(recipe)),
            "parts":records,"metrics":{"part_count":len(records),"triangles":expected,
                "triangle_upper_bound":bound,"bounds_xyz":bounds,
                "sum_part_volumes":sum(r["metrics"]["volume"] for r in records),
                "volume_union":False,"collision_validation":False},
            "runtime_promotion":False}


def preview(data):
    fields(data,["source","size","supersample"])
    size,ss=data["size"],data["supersample"]
    projection.validate_resolution(size,ss)
    result=solve(data["source"])
    recipe=result["recipe"]
    atlas=projection.render_atlas(recipe,mesh(recipe),size,ss)
    return {"contract":PREVIEW,"request":data,"assembly":result,**atlas,
            "status":"review_required","art_approved":False,"training_approved":False,
            "runtime_promotion":False}
