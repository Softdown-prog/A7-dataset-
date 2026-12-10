"""Local authenticated JSON API and browser panel, using the original renderer."""
import argparse
import base64
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

from . import __version__, manager, job_queue, anatomy
from .batch import recipe_for, digest, json_bytes
from .commands import encode, decode
from .geometry import PROFILES as GEOMETRY_PROFILES
from .render import render
from .maps import encode as png_encode, supervision_maps
from .character_appearance import STYLES,make_sample,render_sample
from .appearance_inference import AppearanceModel
from .anatomy_rig import extract_rig

MAX_REQUEST=1024*1024
STATIC=Path(__file__).with_name("panel_ui")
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

def capabilities():
    families={p:[{"family":f,"index":i} for i,(f,s) in enumerate(
        (anatomy.FAMILIES if p=="anatomy-v1" else GEOMETRY_PROFILES[p]).items()) if s=="train"] for p in PROFILES}
    return {"version":__version__,"profiles":PROFILES,"presets":families,
            "coordinate_system":{"x":"right","y":"down","normalized_canvas":[-1,1],
                                 "angle":"radians"},
            "operations":["generate","train"],"preview_is_training":False,
            "api_version":1,"worker_start":"explicit","automatic_promotion":False,
            "generation_profiles":{p:k for k,profiles in manager.PROFILES.items() for p in profiles},
            "appearance_styles":list(STYLES)}

def preset(data):
    if not isinstance(data,dict) or set(data)!={"profile","family","seed","size"}:
        raise ValueError("expected profile, family, seed and size")
    profile,family,seed,size=(data[k] for k in ("profile","family","seed","size"))
    if (profile not in PROFILES or type(seed) is not int or type(size) is not int
            or not (32 if profile=="extended" else 64)<=size<=256):
        raise ValueError("invalid preset configuration")
    options=capabilities()["presets"][profile]
    index=next((p["index"] for p in options if p["family"]==family),None)
    if index is None:
        raise ValueError("preset not in training families")
    if profile=="anatomy-v1":
        recipe=anatomy.generate_recipe(family,seed,size)
    else:
        _,recipe=recipe_for(seed,index,size,profile)
    return recipe

def preview(data):
    if not isinstance(data,dict) or set(data)!={"recipe"} or not isinstance(data["recipe"],dict):
        raise ValueError("expected recipe object")
    recipe=data["recipe"]
    if recipe.get("schema")==anatomy.SCHEMA:
        _,mask,_,labels,rgba=anatomy.assemble(recipe,shaded=True)
        png=png_encode(rgba)
        maps={"mask":png_encode(mask.astype("uint8")*255),"parts":png_encode(labels)}
        commands=None
    else:
        commands=encode(recipe)
        recipe=decode(commands)
        png,_=render(recipe)
        maps=supervision_maps(recipe)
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

def route(root,method,path,data=None):
    if method=="GET":
        if path=="/api/v1/capabilities":
            return capabilities()
        if path=="/api/v1/catalog":
            return manager.catalog(root)
        if path=="/api/v1/jobs":
            return job_queue.list_jobs(root)
        if path.startswith("/api/v1/jobs/") and len(path.split("/"))==5:
            return job_queue.get(root,path.split("/")[-1])
    elif method=="POST":
        if path=="/api/v1/appearance-inference":
            return appearance_preview(root,data)
        if path=="/api/v1/preset":
            return preview({"recipe":preset(data)})
        if path=="/api/v1/preview":
            return preview(data)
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
    raise LookupError("unknown endpoint")

def handler(root,token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,fmt,*args):
            # Do not log credentials, JSON bodies or raw URL queries.
            pass
        def reply(self,status,raw,mime="application/json; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            try:
                self.wfile.write(raw)
            except (BrokenPipeError,ConnectionResetError):
                pass
        def response(self,status,data):
            self.reply(status,json_bytes(data))
        def handle_request(self,method):
            path=urlsplit(self.path).path
            if method=="GET" and path in ("/","/app.js","/style.css"):
                filename,mime={"/":("index.html","text/html; charset=utf-8"),
                               "/app.js":("app.js","text/javascript; charset=utf-8"),
                               "/style.css":("style.css","text/css; charset=utf-8")}[path]
                self.reply(200,(STATIC/filename).read_bytes(),mime)
                return
            authorization=self.headers.get("Authorization","")
            if not hmac.compare_digest(authorization.encode(),("Bearer "+token).encode()):
                self.response(401,{"error":"authentication required"})
                return
            origin=self.headers.get("Origin")
            if origin and origin not in ("http://"+self.headers.get("Host",""),"https://"+self.headers.get("Host","")):
                self.response(403,{"error":"cross-origin request rejected"})
                return
            try:
                data=None
                if method=="POST":
                    if self.headers.get_content_type()!="application/json" or self.headers.get("Transfer-Encoding"):
                        raise ValueError("expected JSON body with content length")
                    size=int(self.headers.get("Content-Length","0"))
                    if not 0<size<=MAX_REQUEST:
                        raise ValueError("invalid request size")
                    data=strict_json(self.rfile.read(size))
                result=route(root,method,path,data)
                self.response(200,result)
            except LookupError as exc:
                self.response(404,{"error":str(exc)})
            except (ValueError,TypeError,KeyError,IndexError,AttributeError,ArithmeticError,RecursionError) as exc:
                self.response(400,{"error":str(exc)})
            except (OSError,sqlite3.Error) as exc:
                self.response(409,{"error":str(exc)})
        def do_GET(self):
            self.handle_request("GET")
        def do_POST(self):
            self.handle_request("POST")
    return Handler

def main():
    p=argparse.ArgumentParser(description="Local A7 Dataset Forge panel")
    p.add_argument("--root",required=True)
    p.add_argument("--port",type=int,default=8765)
    a=p.parse_args()
    token=os.environ.get("A7_PANEL_TOKEN","")
    if len(token)<24:
        p.exit(2,"Set a strong A7_PANEL_TOKEN (at least 24 characters).\n")
    # Local only, including inside a container. Use an authorized SSH tunnel.
    with ThreadingHTTPServer(("127.0.0.1",a.port),handler(Path(a.root).resolve(),token)) as server:
        print(f"Dataset Forge panel: http://127.0.0.1:{server.server_port}",flush=True)
        server.serve_forever()

if __name__=="__main__":
    main()
