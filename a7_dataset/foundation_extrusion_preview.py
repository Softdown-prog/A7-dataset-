"""Four-direction CPU preview for an explicit foundation extrusion."""
import base64
from io import BytesIO

from PIL import Image

from . import foundation_extrusion as extrusion
from . import foundation_geometry as foundation
from .canvas_geometry import fields, require
from .volume_engine.volumetric import mesh, render, DIRECTIONS, MAX_FRAME_SIZE, MAX_RASTER_EDGE
from .volume_engine.volume_materials import settings, ShadowMap

CONTRACT = "A7_FOUNDATION_EXTRUSION_PREVIEW_V1"
SUPERSAMPLES = (1,2,3)
ORDER = ("south","east","north","west")


def capabilities():
    return {"contract":CONTRACT,"endpoint":"foundation-extrusion-preview",
            "sourceContract":extrusion.CONTRACT,"recipeContract":"A7_VOLUMETRIC_V1",
            "directions":list(ORDER),"atlasColumns":2,"atlasRows":2,
            "sizeRange":[32,MAX_FRAME_SIZE],"supersamples":list(SUPERSAMPLES),
            "maxRasterEdge":MAX_RASTER_EDGE,"persistent":False}


def validate_resolution(size,ss):
    require(type(size) is int and 32<=size<=MAX_FRAME_SIZE,"invalid frame size")
    require(type(ss) is int and ss in SUPERSAMPLES,"invalid supersampling")
    require(size*ss<=MAX_RASTER_EDGE,"supersampled raster exceeds native limit")



def render_atlas(recipe,triangles,size,ss):
    validate_resolution(size,ss)
    views=[]
    _,light,_,_,_,shadows=settings(recipe)
    # The shadow map depends on world geometry and light, not the camera.
    shadow_map=ShadowMap(triangles,light) if shadows else None
    with Image.new("RGBA",(2*size,2*size)) as atlas:
        for i,direction in enumerate(ORDER):
            x,y=(i%2)*size,(i//2)*size
            with render(recipe,triangles,direction,size,supersample=ss,shadow_map=shadow_map) as image:
                require(image.mode=="RGBA" and image.size==(size,size),"invalid native render")
                box=image.getchannel("A").getbbox()
                atlas.paste(image,(x,y))
                views.append({"direction":direction,"rect":[x,y,size,size],
                              "alpha_bbox":list(box) if box else None,
                              "touches_frame":bool(box and (box[0]==0 or box[1]==0 or
                                                           box[2]==size or box[3]==size))})
        buffer=BytesIO()
        atlas.save(buffer,format="PNG",compress_level=6)
        raw=buffer.getvalue()
    return {"views":views,"atlas":{"media_type":"image/png","bytes":len(raw),
                "sha256":foundation.digest(raw),"base64":base64.b64encode(raw).decode("ascii"),
                "width":2*size,"height":2*size}}


def preview(data):
    fields(data,["source","size","supersample"])
    size,ss=data["size"],data["supersample"]
    validate_resolution(size,ss)
    result=extrusion.solve(data["source"])
    recipe=result["recipe"]
    atlas=render_atlas(recipe,mesh(recipe),size,ss)
    return {"contract":CONTRACT,"request":data,"extrusion":result,**atlas,
            "status":"review_required","art_approved":False,"training_approved":False,
            "runtime_promotion":False}
