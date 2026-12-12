"""Stream an existing synchronized atlas into an unapproved, portable ZIP."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_STORED

from ..batch import digest, json_bytes
from . import volume_pass_atlas as atlas

SCHEMA = "A7_VOLUME_ANIMATION_BUNDLE_V1"
CHUNK = 1024 * 1024
MAX_FILE = 80 * 1024 * 1024
MAX_JSON = 2 * 1024 * 1024
MAX_TOTAL = 4 * 1024**3
INPUTS = {"recipe.json", "clip.json", "request.json"}
OPTIONAL = {"mask_spec.json"}
META = INPUTS | OPTIONAL | {"atlas.json", "source-animation.json", "rig.json"}
PAGE_FILE = re.compile(r"page-0[0-7]/(" + "|".join(atlas.FORMATS) + r")\.png")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(value):
    return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None


def safe_name(name):
    return name in META or PAGE_FILE.fullmatch(name) is not None


def receipt(raw):
    return {"bytes":len(raw),"sha256":digest(raw)}


def png_header(raw, fmt, size):
    require(len(raw)>=33 and raw[:8]==b"\x89PNG\r\n\x1a\n"
            and raw[12:16]==b"IHDR" and int.from_bytes(raw[8:12],"big")==13
            and tuple(raw[24:26])==atlas.PNG_TYPES[fmt]
            and [int.from_bytes(raw[16:20],"big"),int.from_bytes(raw[20:24],"big")]==size,
            "atlas PNG header mismatch")


def inventory(root):
    """Build a fixed path allowlist from the existing atlas and source receipt."""
    raw=atlas.read(root,"atlas.json",limit=MAX_JSON)
    m=json.loads(raw)
    atlas.review(m)
    require(m["schema"]==atlas.SCHEMA and m["channels"]==atlas.FORMATS
            and m["packing"]=="fixed_cells_no_padding_no_resize",
            "unsupported atlas schema or packing")
    size=m["frame_size"][0]
    count=m["frame_count"]
    require(m["frame_size"]==[size,size] and m["row_order"]==list(atlas.volume.DIRECTIONS),
            "invalid atlas frame layout")
    layout=atlas.layout(size,count,m["max_page_edge"])
    require(len(m["pages"])==len(layout),"incomplete atlas pages")
    require(sha(m["source_sha256"]),"invalid source receipt hash")
    original=atlas.read(root,"source-animation.json",m["source_sha256"],limit=MAX_JSON)
    source=json.loads(original)
    atlas.review(source)
    require(source["schema"]==atlas.sequence.SCHEMA and source["atlas_layout_only"] is True,
            "invalid source animation receipt")
    for key in ("clip_id","frame_count","frame_duration_ms","loop","row_order","camera","input_sha256"):
        require(m[key]==source[key],"source metadata mismatch: "+key)
    require(source["size"]==[size,size] and source["atlas_size"]==[size*count,4*size]
            and m["shared"]["camera_depth"]["range"]==source["depth_range"],
            "source layout or depth mismatch")
    hashes=m["input_sha256"]
    require(set(hashes) in (INPUTS,INPUTS|OPTIONAL),"unexpected input inventory")
    small={"atlas.json":raw,"source-animation.json":original}
    for name,value in hashes.items():
        require(sha(value),"invalid input hash")
        small[name]=atlas.read(root,name,value,limit=MAX_JSON)
    recipe,clip,request=(json.loads(small[k]) for k in ("recipe.json","clip.json","request.json"))
    require(isinstance(recipe.get("rig"),dict) and recipe["camera"]==m["camera"]
            and clip["id"]==m["clip_id"] and clip["frameCount"]==count
            and clip["frameDurationMs"]==m["frame_duration_ms"] and clip["loop"]==m["loop"]
            and request=={"size":size,"depth_range":source["depth_range"]},
            "input recipe or clip mismatch")
    small["rig.json"]=json_bytes(recipe["rig"])
    require(len(small["rig.json"])<=MAX_JSON,"rig exceeds byte budget")
    entries={}
    frame_refs={}
    for page,(first,n) in enumerate(layout):
        p=m["pages"][page]
        dims=[n*size,4*size]
        require(p["page"]==page and p["first_frame"]==first and p["frame_count"]==n
                and p["size"]==dims and set(p["images"])==set(atlas.FORMATS),
                "invalid page layout")
        for key,fmt in atlas.FORMATS.items():
            name=f"page-{page:02d}/{key}.png"
            entry=p["images"][key]
            require(entry["path"]==name and entry["format"]==fmt
                    and type(entry["bytes"]) is int and 33<=entry["bytes"]<=MAX_FILE
                    and sha(entry["sha256"]),"invalid page receipt")
            entries[name]={"bytes":entry["bytes"],"sha256":entry["sha256"],
                           "format":fmt,"size":dims}
        for row,direction in enumerate(m["row_order"]):
            refs=source["directions"][direction]
            require(len(refs)==count,"incomplete source direction")
            for index in range(first,first+n):
                ref=refs[index]
                require(ref["frame"]==index and ref["atlas_rect"]==[index*size,row*size,size,size]
                        and ref["manifest"]==f"{direction}/{index:02d}/manifest.json"
                        and sha(ref["sha256"]),"invalid source frame receipt")
                frame_refs[direction,index]=(page,[(index-first)*size,row*size,size,size],ref["sha256"])
    require(len(m["frames"])==4*count,"incomplete atlas frames")
    for f in m["frames"]:
        key=(f["direction"],f["frame"])
        require(key in frame_refs,"duplicate or unknown frame")
        page,rect,source_hash=frame_refs.pop(key)
        require(f["page"]==page and f["rect"]==rect
                and f["source_manifest_sha256"]==source_hash
                and set(f["source_png_sha256"])==set(atlas.FORMATS)
                and all(sha(v) for v in f["source_png_sha256"].values()),
                "frame receipt mismatch")
    require(not frame_refs,"missing atlas frames")
    files={name:receipt(value) for name,value in small.items()}
    files.update({name:{"bytes":v["bytes"],"sha256":v["sha256"]} for name,v in entries.items()})
    require(sum(v["bytes"] for v in files.values())<=MAX_TOTAL,"bundle exceeds total byte budget")
    manifest={"schema":SCHEMA,**atlas.FLAGS,"atlas_sha256":digest(raw),
              "source_sha256":digest(original),"clip_id":m["clip_id"],
              "frame_count":count,"frame_size":[size,size],"row_order":m["row_order"],
              "page_count":len(layout),"channels":atlas.FORMATS,
              "rig_path":"rig.json","rig_source":"recipe.json:rig",
              "source_frames_included":False,"files":files}
    return manifest,small,entries


def info(name):
    value=ZipInfo(name,date_time=(1980,1,1,0,0,0))
    value.compress_type=ZIP_STORED
    value.create_system=3
    value.external_attr=0o100644<<16
    return value


def copy_page(root,name,meta,archive):
    path=root/name
    require(path.resolve().is_relative_to(root) and path.is_file(),"missing or external page: "+name)
    h=hashlib.sha256()
    total=0
    with path.open("rb") as source, archive.open(info(name),"w") as target:
        block=source.read(CHUNK)
        png_header(block,meta["format"],meta["size"])
        while block:
            total+=len(block)
            require(total<=meta["bytes"],"page grew during export: "+name)
            h.update(block)
            target.write(block)
            block=source.read(CHUNK)
    require(total==meta["bytes"] and h.hexdigest()==meta["sha256"],
            "page hash or byte count mismatch: "+name)


def verify(path):
    """Verify the archive inventory and bytes without extracting any member."""
    with ZipFile(path,"r") as archive:
        members=archive.infolist()
        require(len(members)<=72,"too many archive members")
        by_name={v.filename:v for v in members}
        require(len(by_name)==len(members) and "bundle.json" in by_name,
                "duplicate member or missing bundle receipt")
        require(all(v.compress_type==ZIP_STORED and not v.is_dir() and not v.flag_bits&1
                    and v.file_size==v.compress_size and 0<=v.file_size<=MAX_FILE
                    for v in members),"unsupported ZIP member")
        require(by_name["bundle.json"].file_size<=MAX_JSON,"bundle receipt too large")
        m=json.loads(archive.read("bundle.json"))
        atlas.review(m)
        require(m["schema"]==SCHEMA,"unsupported bundle schema")
        files=m["files"]
        require(set(files)|{"bundle.json"}==set(by_name) and "bundle.json" not in files
                and (META-OPTIONAL)<=set(files) and all(safe_name(n) for n in files),
                "bundle inventory mismatch")
        require(sum(v.file_size for v in members)<=MAX_TOTAL+MAX_JSON,"bundle exceeds byte budget")
        for name,entry in files.items():
            require(type(entry["bytes"]) is int and entry["bytes"]==by_name[name].file_size
                    and sha(entry["sha256"]),"invalid member receipt: "+name)
            if name in META:
                require(entry["bytes"]<=MAX_JSON,"metadata too large")
            h=hashlib.sha256()
            with archive.open(name) as source:
                while block:=source.read(CHUNK):
                    h.update(block)
            require(h.hexdigest()==entry["sha256"],"member hash mismatch: "+name)
        a=json.loads(archive.read("atlas.json"))
        atlas.review(a)
        require(a["schema"]==atlas.SCHEMA and a["channels"]==atlas.FORMATS and m["channels"]==atlas.FORMATS
                and m["atlas_sha256"]==files["atlas.json"]["sha256"]
                and m["source_sha256"]==files["source-animation.json"]["sha256"]==a["source_sha256"]
                and m["page_count"]==len(a["pages"]) and m["clip_id"]==a["clip_id"]
                and m["frame_count"]==a["frame_count"] and m["frame_size"]==a["frame_size"]
                and m["row_order"]==a["row_order"] and m["source_frames_included"] is False,
                "atlas and bundle receipt mismatch")
        expected=set(META-OPTIONAL)|set(a["input_sha256"])
        require(set(a["input_sha256"]) in (INPUTS,INPUTS|OPTIONAL),"invalid input inventory")
        for name,value in a["input_sha256"].items():
            require(name in files and files[name]["sha256"]==value,"input hash mismatch")
        for page,p in enumerate(a["pages"]):
            require(set(p["images"])==set(atlas.FORMATS),"incomplete page channels")
            for key,fmt in atlas.FORMATS.items():
                name=f"page-{page:02d}/{key}.png"
                entry=p["images"][key]
                require(name in files and entry["path"]==name and entry["format"]==fmt
                        and files[name]=={"bytes":entry["bytes"],"sha256":entry["sha256"]},
                        "page receipt mismatch")
                with archive.open(name) as image:
                    png_header(image.read(33),fmt,p["size"])
                expected.add(name)
        require(set(files)==expected,"unexpected files in bundle")
        recipe=json.loads(archive.read("recipe.json"))
        require(isinstance(recipe.get("rig"),dict)
                and archive.read("rig.json")==json_bytes(recipe["rig"]),"rig copy mismatch")
        return m


def export(source,output):
    """Write, verify and publish a new ZIP with no replacement of existing files."""
    root=Path(source).resolve()
    output=Path(output)
    require(root.is_dir(),"missing atlas directory")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    manifest,small,pages=inventory(root)
    small["bundle.json"]=json_bytes(manifest)
    require(len(small["bundle.json"])<=MAX_JSON,"bundle receipt too large")
    output.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix=".a7-animation-bundle-",suffix=".zip",dir=output.parent)
    os.close(fd)
    try:
        with ZipFile(temp,"w",compression=ZIP_STORED,allowZip64=True) as archive:
            for name in sorted(set(small)|set(pages)):
                if name in small:
                    archive.writestr(info(name),small[name])
                else:
                    copy_page(root,name,pages[name],archive)
        require(verify(temp)==manifest,"ZIP verification mismatch")
        h=hashlib.sha256()
        with open(temp,"rb") as source_file:
            while block:=source_file.read(CHUNK):
                h.update(block)
        result={"manifest":manifest,"archive":{"bytes":os.path.getsize(temp),"sha256":h.hexdigest()}}
        # Atomic no-replace publication on the same filesystem (hard link).
        os.link(temp,output)
        return result
    finally:
        Path(temp).unlink(missing_ok=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    build=commands.add_parser("export")
    build.add_argument("--source",required=True,type=Path)
    build.add_argument("--output",required=True,type=Path)
    check=commands.add_parser("verify")
    check.add_argument("--archive",required=True,type=Path)
    args=parser.parse_args()
    result=export(args.source,args.output) if args.command=="export" else verify(args.archive)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
