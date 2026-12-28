"""Local authenticated JSON API and browser panel, using the original renderer."""
import argparse
import base64
import hmac
import json
import os
from pathlib import Path
import sqlite3

from . import __version__, manager, job_queue, anatomy, drawing_lab, drawing_sessions, drawing_worker, drawing_effects
from .batch import recipe_for, digest, json_bytes
from .commands import encode, decode
from .geometry import PROFILES as GEOMETRY_PROFILES
from .render import render
from .maps import encode as png_encode, supervision_maps
from .character_appearance import STYLES,render_sample
from .appearance_inference import AppearanceModel
from .anatomy_rig import extract_rig
from .directional_review import review as review_directions
from . import organic
from .composition import PANEL_STAFF_STUDY
from .panel_attachments import resize_attached, staff_study
from . import geometry_authoring, panel_volume, foundation_preview, foundation_composition, foundation_extrusion_preview, foundation_assembly, foundation_appearance_comparison

from . import graphics_core, render_passes
from .graphics_core.examples import shield as graphics_example

MAX_REQUEST=1024*1024
# Full Drawing Lab scenes can contain 10,000 detailed shapes. Other routes retain
# their original request budgets, including incremental operations.
MAX_DRAWING_REQUEST=32*1024*1024
DRAWING_SCENE_ENDPOINTS=frozenset({"drawing-lab/preview","drawing-lab/sessions"})

def request_budget(endpoint):
    if endpoint == "model-chat":
        return 2048
    return MAX_DRAWING_REQUEST if endpoint in DRAWING_SCENE_ENDPOINTS else MAX_REQUEST

STATIC=Path(__file__).resolve().with_name("panel_ui")
TEMPLATES=Path(__file__).resolve().with_name("panel_templates")
PROFILES={"extended":"primitive","objects-v2":"object",
          "objects-diverse-v1":"object","anatomy-v1":"anatomy"}

def strict_json(raw):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:
                raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    def reject(v):
        raise ValueError("nonfinite JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject)

def volume_pass_capabilities():
    from .volume_engine.volume_render_passes import capabilities
    return capabilities()

def animation_pass_capabilities():
    from .volume_engine.volume_animation_passes import capabilities
    return capabilities()

def graphics_surface_capabilities():
    from .graphics_core.surface_passes import capabilities
    return capabilities()

def graphics_lighting_capabilities():
    from .graphics_core.surface_lighting import capabilities
    return capabilities()

def graphics_bundle_capabilities():
    from .graphics_core.surface_bundle import capabilities
    return capabilities()

def graphics_effect_animation_capabilities():
    from .graphics_core.effect_animation import capabilities
    return capabilities()

def drawing_effect_animation_capabilities():
    from .drawing_effect_animation import capabilities
    return capabilities()

def graphics_effect_occlusion_capabilities():
    from .graphics_core.effect_occlusion import capabilities
    return capabilities()

def graphics_effect_emission_capabilities():
    from .graphics_core.effect_emission import capabilities
    return capabilities()

def graphics_effect_composition_capabilities():
    from .graphics_core.effect_composition import capabilities
    return capabilities()

def capabilities():
    families={p:[{"family":f,"index":i} for i,(f,s) in enumerate(
        (anatomy.FAMILIES if p=="anatomy-v1" else GEOMETRY_PROFILES[p]).items()) if s=="train"] for p in PROFILES}
    families["estudo-de-encaixes"]=[{"family":PANEL_STAFF_STUDY,"index":0}]
    return {"version":__version__,"profiles":{**PROFILES,"estudo-de-encaixes":"object-preview"},"presets":families,
            "coordinate_system":{"x":"right","y":"down","normalized_canvas":[-1,1],
                                 "angle":"radians"},
            "operations":["generate","train"],"preview_is_training":False,
            "api_version":1,"worker_start":"explicit","automatic_promotion":False,
            "generation_profiles":{p:k for k,profiles in manager.PROFILES.items() for p in profiles},
            "appearance_styles":list(STYLES),
            "directional_preview_families":[f for f,s in anatomy.FAMILIES.items() if s=="train"],
            "geometry_authoring":geometry_authoring.capabilities(),
            "foundation_preview":foundation_preview.capabilities(),
            "foundation_composition":foundation_composition.capabilities(),
            "foundation_extrusion_preview":foundation_extrusion_preview.capabilities(),
            "foundation_assembly":foundation_assembly.capabilities(),
            "volume_animation":panel_volume.capabilities(),
            "volume_comparison":panel_volume.comparison_capabilities(),
            "graphics_core":graphics_core.capabilities(),
            "graphics_surface_passes":graphics_surface_capabilities(),
            "graphics_lighting":graphics_lighting_capabilities(),
            "graphics_bundle":graphics_bundle_capabilities(),
            "graphics_effect_composition":graphics_effect_composition_capabilities(),
            "graphics_effect_emission":graphics_effect_emission_capabilities(),
            "graphics_effect_occlusion":graphics_effect_occlusion_capabilities(),
            "drawing_effect_animation":drawing_effect_animation_capabilities(),
            "graphics_effect_animation":graphics_effect_animation_capabilities(),
            "render_passes":render_passes.capabilities(),
            "volume_render_passes":volume_pass_capabilities(),
            "volume_animation_passes":animation_pass_capabilities()}

def preset(data):
    if not isinstance(data,dict) or set(data)!={"profile","family","seed","size"}:
        raise ValueError("expected profile, family, seed and size")
    profile,family,seed,size=(data[k] for k in ("profile","family","seed","size"))
    if (profile not in capabilities()["profiles"] or type(seed) is not int or type(size) is not int
            or not (32 if profile=="extended" else 64)<=size<=256):
        raise ValueError("invalid preset configuration")
    options=capabilities()["presets"][profile]
    index=next((p["index"] for p in options if p["family"]==family),None)
    if index is None:
        raise ValueError("preset not in training families")
    if profile=="estudo-de-encaixes":
        return staff_study(seed,size)
    if profile=="anatomy-v1":
        recipe=anatomy.generate_recipe(family,seed,size)
    else:
        _,recipe=recipe_for(seed,index,size,profile)
    return recipe

def preview(data, *, visible_part_masks=False):
    if not isinstance(data,dict) or set(data)!={"recipe"} or not isinstance(data["recipe"],dict):
        raise ValueError("expected recipe object")
    recipe=data["recipe"]
    if recipe.get("schema")==organic.SCHEMA:
        arrays=organic.render(recipe)
        png=png_encode(arrays["image"])
        maps={k:png_encode(v) for k,v in arrays.items() if k!="image"}
        commands=None
    elif recipe.get("schema")==anatomy.SCHEMA:
        _,mask,_,labels,rgba=anatomy.assemble(recipe,shaded=True)
        png=png_encode(rgba)
        maps={"mask":png_encode(mask.astype("uint8")*255),"parts":png_encode(labels)}
        commands=None
    else:
        commands=encode(recipe)
        recipe=decode(commands)
        png,_=render(recipe)
        maps=supervision_maps(recipe,visible_part_masks=visible_part_masks)
    def payload(raw):
        return {"sha256":digest(raw),"png_base64":base64.b64encode(raw).decode("ascii")}
    return {"recipe":recipe,"recipe_sha256":digest(json_bytes(recipe)),"commands":commands,
            "image":payload(png),"maps":{k:payload(v) for k,v in maps.items()},
            "status":"review_required","training_approved":False,"art_approved":False}

def appearance_preview(root,data):
    if not isinstance(data,dict) or set(data)!={"body","style","run","report_sha256","weights_sha256"}:
        raise ValueError("expected body, style and explicit managed model identity")
    body=data["body"]
    # Base rig and appearance come from the supplied recipe, never a target corpus.
    from .character_appearance import appearance
    rig=extract_rig(body)
    attrs={**anatomy.condition(body),"style":data["style"]}
    path=manager.directory(root,"runs",data["run"])
    receipt=manager.read_json(path/"run.json")
    if (receipt.get("schema")!=manager.RUN_SCHEMA or receipt.get("id")!=data["run"]
            or receipt.get("kind")!="appearance" or receipt.get("status")!="completed"
            or receipt.get("model_path")!="model"
            or any(receipt.get(k)!=data[k] for k in ("report_sha256","weights_sha256"))
            or (path/"model").is_symlink()):
        raise ValueError("appearance run identity mismatch")
    result=AppearanceModel(path/"model",data["report_sha256"],data["weights_sha256"]).predict(attrs,rig)
    if result["status"]=="predicted":
        try:
            rgba,_,_,_,_=render_sample(body,rig,appearance(body),result["outfit"])
            raw=png_encode(rgba)
            result["preview"]={"status":"review_required","sha256":digest(raw),
                               "png_base64":base64.b64encode(raw).decode("ascii")}
        except ValueError as exc:
            result["preview"]={"status":"rejected","reason":str(exc)}
    return result

class UnknownEndpoint(LookupError):
    pass

def route(root,method,path,data=None):
    if method=="GET":
        if path=="/api/v1/graphics-effect-animation-example":
            from .graphics_core.effect_animation import example
            return example()
        if path=="/api/v1/graphics-effect-occlusion-example":
            from .graphics_core.effect_occlusion import example
            return example()
        if path=="/api/v1/graphics-effect-emission-example":
            from .graphics_core.effect_emission import example
            return example()
        if path=="/api/v1/graphics-effect-composition-example":
            from .graphics_core.effect_composition import example
            return example()
        if path=="/api/v1/graphics-lighting-example":
            from .graphics_core.surface_lighting import example
            return example()
        if path=="/api/v1/graphics-texture-example":
            from .graphics_core.surface_passes import texture_example
            return texture_example()
        if path=="/api/v1/graphics-relief-example":
            from .graphics_core.surface_passes import relief_example
            return relief_example()
        if path=="/api/v1/graphics-surface-example":
            from .graphics_core.surface_passes import example
            return example()
        if path=="/api/v1/graphics-example":
            return graphics_example()
        if path=="/api/v1/drawing-lab/effects/animation-example":
            from .drawing_effect_animation import example
            return example()
        if path=="/api/v1/drawing-lab/effects/catalog":
            return drawing_effects.catalog()
        if path=="/api/v1/drawing-lab/jobs":
            return drawing_worker.listing(root)
        if path.startswith("/api/v1/drawing-lab/jobs/"):
            parts=path.removeprefix("/api/v1/drawing-lab/jobs/").split("/")
            if len(parts)==1:
                return drawing_worker.status(root,parts[0])
            if len(parts)==2 and parts[1]=="result":
                return drawing_worker.result(root,parts[0])
            raise UnknownEndpoint("unknown drawing job endpoint")
        if path=="/api/v1/drawing-lab/sessions":
            return drawing_sessions.list_sessions(root)
        if path.startswith("/api/v1/drawing-lab/sessions/"):
            parts=path.removeprefix("/api/v1/drawing-lab/sessions/").split("/")
            if len(parts)==1:
                return drawing_sessions.read(root,parts[0])
            if len(parts)==2 and parts[1] in ("summary","observe","steps"):
                return {"summary":drawing_sessions.summary,"observe":drawing_sessions.observe,"steps":drawing_sessions.steps}[parts[1]](root,parts[0])
            if len(parts)==2 and parts[1]=="versions":
                return drawing_sessions.versions(root,parts[0])
            if len(parts)==3 and parts[1]=="versions":
                return drawing_sessions.read_version(root,parts[0],int(parts[2]))
            if len(parts)==4 and parts[1:3]==["versions","before"]:
                return drawing_sessions.versions(root,parts[0],int(parts[3]))
            if len(parts)==3 and parts[1]=="layers":
                return drawing_sessions.get_layer(root,parts[0],parts[2])
            raise UnknownEndpoint("unknown drawing endpoint")
        if path=="/api/v1/capabilities":
            return capabilities()
        if path=="/api/v1/catalog":
            return manager.catalog(root)
        if path=="/api/v1/jobs":
            return job_queue.list_jobs(root)
        if path.startswith("/api/v1/jobs/") and len(path.split("/"))==5:
            return job_queue.get(root,path.split("/")[-1])
    elif method=="POST":
        if path=="/api/v1/volume-animation-passes-preview":
            from .volume_engine.volume_animation_passes import preview as animation_pass_preview
            return animation_pass_preview(data)
        if path=="/api/v1/volume-render-passes-preview":
            from .volume_engine.volume_render_passes import preview as volume_pass_preview
            return volume_pass_preview(data)
        if path=="/api/v1/render-passes-preview":
            return render_passes.preview(data)
        if path=="/api/v1/drawing-lab/effects/animation-preview":
            from .drawing_effect_animation import preview as animation_preview
            return animation_preview(data)
        if path=="/api/v1/graphics-effect-animation-batch":
            from .graphics_core.effect_animation import batch_preview
            return batch_preview(data)
        if path=="/api/v1/graphics-effect-animation-preset":
            from .graphics_core.effect_animation import example
            if not isinstance(data,dict) or set(data)!={"family"}:
                raise ValueError("expected effect family")
            return example(data["family"])
        if path=="/api/v1/graphics-effect-animation-preview":
            from .graphics_core.effect_animation import preview as effect_animation_preview
            return effect_animation_preview(data)
        if path=="/api/v1/graphics-effect-occlusion-preview":
            from .graphics_core.effect_occlusion import preview as occlusion_preview
            return occlusion_preview(data)
        if path=="/api/v1/graphics-effect-emission-preview":
            from .graphics_core.effect_emission import preview as emission_preview
            return emission_preview(data)
        if path=="/api/v1/graphics-effect-composition-preview":
            from .graphics_core.effect_composition import preview as effect_preview
            return effect_preview(data)
        if path=="/api/v1/graphics-bundle":
            from .graphics_core.surface_bundle import preview as bundle_preview
            return bundle_preview(data)
        if path=="/api/v1/graphics-lighting-inspect":
            from .graphics_core.surface_lighting import inspect as lighting_inspect
            return lighting_inspect(data)
        if path=="/api/v1/graphics-lighting-preview":
            from .graphics_core.surface_lighting import preview as lighting_preview
            return lighting_preview(data)
        if path=="/api/v1/graphics-surface-passes-preview":
            from .graphics_core.surface_passes import preview as surface_preview
            return surface_preview(data)
        if path=="/api/v1/graphics-preview":
            return graphics_core.preview(data)
        if path=="/api/v1/graphics-attachment-preview":
            from .graphics_core.attachment import attachment_preview
            return attachment_preview(data)
        if path=="/api/v1/drawing-lab/jobs":
            return drawing_worker.enqueue(root,data)
        if path=="/api/v1/drawing-lab/restore":
            return drawing_sessions.restore(root,data)
        if path=="/api/v1/drawing-lab/operations":
            return drawing_sessions.apply_operations(root,data)
        if path=="/api/v1/drawing-lab/sessions":
            return drawing_sessions.write(root,data)
        if path=="/api/v1/drawing-lab/preview":
            return drawing_lab.preview(data)
        if path=="/api/v1/volume-animation-compare":
            return panel_volume.animation_compare(data)
        if path=="/api/v1/volume-animation-preview":
            return panel_volume.animation_preview(data)
        if path=="/api/v1/foundation-appearance-comparison":
            return foundation_appearance_comparison.compare(data)
        if path=="/api/v1/foundation-assembly-preview":
            return foundation_assembly.preview(data)
        if path=="/api/v1/foundation-extrusion-preview":
            return foundation_extrusion_preview.preview(data)
        if path=="/api/v1/foundation-composition-preview":
            return foundation_composition.preview(data)
        if path=="/api/v1/foundation-preview":
            return foundation_preview.preview(data)
        if path=="/api/v1/geometry-operation":
            return geometry_authoring.execute(data)
        if path=="/api/v1/directional-preview":
            if not isinstance(data,dict) or set(data)!={"family","seed","size"}:
                raise ValueError("expected family, seed and size")
            if data["family"] not in capabilities()["directional_preview_families"]:
                raise ValueError("preview restricted to training families")
            return review_directions(data["family"],data["seed"],data["size"])
        if path=="/api/v1/appearance-inference":
            return appearance_preview(root,data)
        if path=="/api/v1/preset":
            return preview({"recipe":preset(data)},visible_part_masks=True)
        if path=="/api/v1/resize-attached":
            if not isinstance(data,dict) or set(data)!={"recipe","part","radii"}:
                raise ValueError("expected recipe, part and radii")
            recipe=resize_attached(data["recipe"],data["part"],data["radii"])
            return preview({"recipe":recipe},visible_part_masks=True)
        if path=="/api/v1/preview":
            return preview(data,visible_part_masks=True)
        if path=="/api/v1/jobs":
            if not isinstance(data,dict) or set(data)!={"id","request"}:
                raise ValueError("expected id and request")
            return job_queue.enqueue(root,data["id"],data["request"])
        if path in ("/api/v1/cancel","/api/v1/recover"):
            if not isinstance(data,dict) or set(data)!={"id"}:
                raise ValueError("expected job id")
            fn=job_queue.cancel if path.endswith("/cancel") else job_queue.recover
            return fn(root,data["id"])
        if path=="/api/v1/run-next":
            if data!={"confirm":True}:
                raise ValueError("explicit execution confirmation required")
            return job_queue.run_next(root)
    raise UnknownEndpoint("unknown endpoint")

def create_app(root=None,token=None,*,model_chat=None):
    """Flask factory; opening the app must not modify the persistent library."""
    from flask import Flask, Response, render_template, request, send_from_directory
    from jinja2 import StrictUndefined
    from werkzeug.exceptions import HTTPException
    if root is None:
        root=os.environ.get("A7_PANEL_ROOT")
    if token is None:
        token=os.environ.get("A7_PANEL_TOKEN","")
    if not root or not isinstance(token,str) or len(token)<24:
        raise ValueError("Set A7_PANEL_ROOT and a strong A7_PANEL_TOKEN (at least 24 characters)")
    root=Path(root).resolve()
    app=Flask(__name__,static_folder=None,template_folder=str(TEMPLATES))
    app.config.update(MAX_CONTENT_LENGTH=MAX_REQUEST,DEBUG=False)
    app.jinja_env.undefined=StrictUndefined
    from .model_chat import ChatBusy, ChatUnavailable, ModelChat
    chat = model_chat if model_chat is not None else ModelChat.from_environment()

    def response(data,status=200):
        return Response(json_bytes(data),status=status,content_type="application/json; charset=utf-8")

    @app.after_request
    def security_headers(r):
        r.headers["Cache-Control"]="no-store"
        r.headers["X-Content-Type-Options"]="nosniff"
        r.headers["Referrer-Policy"]="no-referrer"
        r.headers["X-Frame-Options"]="DENY"
        r.headers["Content-Security-Policy"]="default-src 'self'; img-src 'self' data: blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        return r

    @app.get("/")
    def index():
        return render_template("index.html",version=__version__)

    @app.get("/drawing-lab")
    def drawing_lab_page():
        return render_template("drawing_lab.html",version=__version__,max_layers=drawing_lab.MAX_LAYERS)

    @app.get("/chat")
    def chat_page():
        return render_template("chat.html",version=__version__,configured=chat is not None)

    @app.get("/<any(app.js,style.css,'drawing-lab.js','drawing-lab.css','model-chat.js'):filename>")
    def asset_file(filename):
        return send_from_directory(STATIC,filename)

    @app.before_request
    def protect_api():
        if request.path=="/api/v1" or request.path.startswith("/api/v1/"):
            public_chat = request.path == "/api/v1/model-chat" and request.method == "POST"
            if not public_chat and not hmac.compare_digest(request.headers.get("Authorization","").encode(),
                                                           ("Bearer "+token).encode()):
                return response({"error":"authentication required"},401)
            origin=request.headers.get("Origin")
            if origin and origin not in ("http://"+request.host,"https://"+request.host):
                return response({"error":"cross-origin request rejected"},403)
        return None

    @app.route("/api/v1/<path:endpoint>",methods=["GET","POST"],provide_automatic_options=False)
    def api(endpoint):
        try:
            data=None
            if request.method=="POST":
                if request.mimetype!="application/json" or request.headers.get("Transfer-Encoding"):
                    raise ValueError("expected JSON body with content length")
                size=request.content_length
                if size is None or size<=0:
                    raise ValueError("invalid request size")
                budget=request_budget(endpoint)
                if size>budget:
                    return response({"error":"request exceeds format budget"},413)
                request.max_content_length=budget
                raw=request.get_data(cache=False)
                if len(raw)!=size:
                    raise ValueError("incomplete JSON body")
                data=strict_json(raw)
            if endpoint == "model-chat":
                if request.method != "POST":
                    return response({"error":"use POST"},405)
                if (not isinstance(data,dict) or set(data)!={"prompt"} or
                        not isinstance(data["prompt"],str) or not data["prompt"].strip() or
                        len(data["prompt"].encode("utf-8")) > 256):
                    return response({"error":"envie uma mensagem de até 256 bytes"},400)
                if chat is None:
                    return response({"error":"modelo experimental não configurado"},503)
                try:
                    return response(chat.reply(data["prompt"]))
                except ChatBusy:
                    return response({"error":"o modelo está ocupado"},429)
                except ChatUnavailable:
                    return response({"error":"modelo experimental indisponível"},503)
            return response(route(root,request.method,"/api/v1/"+endpoint,data))
        except drawing_sessions.RevisionConflict as exc:
            return response({"error":"revision conflict","current_revision":exc.current},409)
        except drawing_worker.MissingJob:
            return response({"error":"drawing job not found"},404)
        except drawing_sessions.SessionMissing:
            return response({"error":"drawing session not found"},404)
        except UnknownEndpoint as exc:
            return response({"error":str(exc)},404)
        except (ValueError,TypeError,KeyError,IndexError,AttributeError,ArithmeticError,RecursionError) as exc:
            return response({"error":str(exc)},400)
        except (OSError,sqlite3.Error) as exc:
            return response({"error":str(exc)},409)

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return response({"error":exc.name},exc.code)

    return app

def main():
    p=argparse.ArgumentParser(description="Local A7 Dataset Forge panel (Flask/Jinja2)")
    p.add_argument("--root",required=True)
    p.add_argument("--port",type=int,default=8765)
    a=p.parse_args()
    try:
        app=create_app(a.root)
    except (ValueError,ImportError) as exc:
        p.exit(2,f"error: {exc}\nInstall requirements-panel.txt and configure A7_PANEL_TOKEN.\n")
    # Local development server only. No debugger/reloader or public bind.
    from werkzeug.serving import WSGIRequestHandler
    class QuietHandler(WSGIRequestHandler):
        def log_request(self,code="-",size="-"):
            pass
    app.run(host="127.0.0.1",port=a.port,debug=False,use_reloader=False,
            threaded=True,request_handler=QuietHandler)

if __name__=="__main__":
    main()
