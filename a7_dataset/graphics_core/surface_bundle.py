"""Portable, deterministic static surface review bundle. Never promotes assets."""
import base64
from io import BytesIO
import re
from zipfile import ZipFile, ZipInfo, ZIP_STORED

from ..batch import digest, json_bytes
from . import surface_passes, surface_lighting, scene

SCHEMA = "A7_GRAPHICS_REVIEW_BUNDLE_V1"
MAX_BYTES = 32*1024*1024
CHANNELS = ("beauty","albedo","normal","height","emissive","coverage","part_ids","material_ids")
SURFACE_SCHEMAS = (surface_passes.SCHEMA,surface_passes.RELIEF_SCHEMA,surface_passes.TEXTURE_SCHEMA)


def capabilities():
    return {"schema":SCHEMA,"endpoint":"/api/v1/graphics-bundle",
            "available":surface_passes.capabilities()["available"],
            "supportedSchemas":[*SURFACE_SCHEMAS,surface_lighting.SCHEMA],
            "maxBytes":MAX_BYTES,"requiresPreviewHashes":True,
            "staticOnly":True,"persistent":False,"training":False}


def _sha(value):
    return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None


def _expected(value, keys):
    scene.fields(value,("recipe_sha256","channels"))
    scene.require(_sha(value["recipe_sha256"]),"invalid preview recipe hash")
    channels=value["channels"]
    scene.require(isinstance(channels,dict) and set(channels)==set(keys)
                  and all(_sha(v) for v in channels.values()),"invalid preview channel hashes")


def _review(manifest):
    scene.require(manifest["status"]=="review_required" and
                  all(manifest[k] is False for k in ("art_approved","training_approved","runtime_promotion")),
                  "expected unapproved review manifest")


def _verify_file(key, raw, receipt):
    scene.require(isinstance(raw,bytes) and receipt["path"]==key+".png"
                  and receipt["bytes"]==len(raw) and receipt["sha256"]==digest(raw),
                  "render receipt mismatch: "+key)


def _zip(entries):
    """PNG already compressed; fixed order, timestamps and attributes."""
    scene.require(sum(map(len,entries.values()))<=MAX_BYTES,"bundle exceeds byte budget")
    stream=BytesIO()
    with ZipFile(stream,"w",compression=ZIP_STORED,allowZip64=False) as archive:
        for name,raw in sorted(entries.items()):
            info=ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.compress_type=ZIP_STORED
            info.create_system=3
            info.external_attr=0o100644<<16
            archive.writestr(info,raw)
    raw=stream.getvalue()
    scene.require(len(raw)<=MAX_BYTES,"ZIP exceeds byte budget")
    return raw


def build(recipe, expected):
    """Re-render once and require exact parity with the supplied preview hashes."""
    scene.require(isinstance(recipe,dict),"expected recipe object")
    schema=recipe.get("schema")
    lit=schema==surface_lighting.SCHEMA
    scene.require(lit or schema in SURFACE_SCHEMAS,"unsupported static recipe")
    keys=CHANNELS+("lit",) if lit else CHANNELS
    _expected(expected,keys)
    recipe_raw=json_bytes(recipe)
    recipe_hash=digest(recipe_raw)
    scene.require(recipe_hash==expected["recipe_sha256"],
                  "recipe differs from preview; render again")
    if lit:
        report,lit_raw,maps=surface_lighting.build(recipe)
        manifest=report["surface_manifest"]
        _review(report)
        scene.require(report["recipe_sha256"]==recipe_hash and
                      manifest["recipe_sha256"]==digest(json_bytes(recipe["surface"])),
                      "lighting recipe receipt mismatch")
        _verify_file("lit",lit_raw,report["image"])
    else:
        manifest,maps=surface_passes.build(recipe)
        report=None
        scene.require(manifest["recipe_sha256"]==recipe_hash,"surface recipe receipt mismatch")
    _review(manifest)
    scene.require(set(maps)==set(CHANNELS) and
                  {k for k,v in manifest["channels"].items() if v["available"]}==set(CHANNELS),
                  "incomplete static surface channels")
    from .surface_integrity import validate as validate_maps
    validate_maps(manifest,maps,lit=lit_raw if lit else None,
                  lit_receipt=report["image"] if lit else None)
    entries={"recipe.json":recipe_raw,"manifest.json":json_bytes(manifest)}
    for key in CHANNELS:
        raw=maps[key]
        _verify_file(key,raw,manifest["channels"][key])
        entries[key+".png"]=raw
    if lit:
        entries["lit.png"]=lit_raw
        entries["lighting.json"]=json_bytes(report)
        entries["surface.json"]=json_bytes(recipe["surface"])
    for key in keys:
        scene.require(digest(entries[key+".png"])==expected["channels"][key],
                      "preview changed: "+key+"; render again")
    bundle={"schema":SCHEMA,"recipe_schema":schema,"recipe_sha256":recipe_hash,
            "surface_manifest":"manifest.json","lighting_manifest":"lighting.json" if lit else None,
            "size":manifest["size"],"channels":list(keys),
            "unavailable":{k:v.get("reason","unsupported") for k,v in manifest["channels"].items()
                           if not v["available"]},
            "status":"review_required","art_approved":False,
            "training_approved":False,"runtime_promotion":False,
            "files":{name:{"bytes":len(raw),"sha256":digest(raw)} for name,raw in sorted(entries.items())}}
    entries["bundle.json"]=json_bytes(bundle)
    raw=_zip(entries)
    return bundle,raw


def preview(data):
    scene.fields(data,("recipe","expected"))
    manifest,raw=build(data["recipe"],data["expected"])
    return {"manifest":manifest,"archive":{"name":"a7-review-"+manifest["recipe_sha256"][:12]+".zip",
             "media_type":"application/zip","bytes":len(raw),"sha256":digest(raw),
             "base64":base64.b64encode(raw).decode("ascii")}}
