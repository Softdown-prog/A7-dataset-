"""Semantic checks on native, aligned, opaque vector render passes."""
import hashlib
from io import BytesIO

import numpy as np
from PIL import Image

FORMATS = {"beauty":("RGBA8",8,6,"srgb"),"albedo":("RGBA8",8,6,"srgb"),
           "normal":("RGBA8",8,6,"linear"),"emissive":("RGBA8",8,6,"srgb"),
           "coverage":("L8",8,0,"linear"),"height":("L16",16,0,"linear"),
           "part_ids":("L8",8,0,"integer"),"material_ids":("L8",8,0,"integer")}
CHUNK = 65536


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(raw, receipt, key, size, fmt):
    name, bits, color, space = fmt
    require(isinstance(raw,bytes) and len(raw)>=33 and
            receipt.get("path")==key+".png" and receipt.get("format")==name and
            receipt.get("color_space")==space and receipt.get("bytes")==len(raw) and
            receipt.get("sha256")==hashlib.sha256(raw).hexdigest(),"invalid receipt: "+key)
    require(raw[:16]==b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" and
            tuple(raw[24:26])==(bits,color) and
            int.from_bytes(raw[16:20],"big")==size and
            int.from_bytes(raw[20:24],"big")==size,"invalid PNG header: "+key)
    with Image.open(BytesIO(raw)) as im:
        require(im.format=="PNG" and im.size==(size,size),"invalid PNG: "+key)
        value=np.array(im)
    shape=(size,size,4) if color==6 else (size,size)
    require(value.shape==shape,"invalid shape: "+key)
    if bits==16:
        require(np.issubdtype(value.dtype,np.integer) and
                int(value.min())>=0 and int(value.max())<=65535,"invalid PNG16: "+key)
    else:
        require(value.dtype==np.uint8,"invalid PNG8: "+key)
    return value


def legend(entries, key):
    require(isinstance(entries,list) and len(entries)<=128,"invalid legend: "+key)
    result={}
    names=set()
    for entry in entries:
        code=entry["code"]
        name=entry[key]
        require(type(code) is int and 1<=code<=128 and code not in result and
                isinstance(name,str) and name and name not in names,"invalid legend: "+key)
        result[code]=entry
        names.add(name)
    return result


def validate(manifest, maps, *, lit=None, lit_receipt=None):
    """Validate all channels; hashes alone do not prove spatial alignment.

    Applies only to opaque Graphics Surfaces V1/V2/V3, including AA edges.
    Reads a bounded number of native arrays and does not modify any bytes.
    """
    size=manifest["size"][0]
    require(type(size) is int and 32<=size<=1024 and manifest["size"]==[size,size]
            and manifest["crop"]==[0,0,size,size] and manifest["origin"]=="top_left",
            "invalid surface canvas")
    channels=manifest["channels"]
    require(set(maps)==set(FORMATS) and set(channels)==set(FORMATS)|{"camera_depth"} and
            channels["camera_depth"].get("available") is False and
            all(channels[k].get("available") is True for k in FORMATS),"incomplete native maps")
    def channel(key):
        return read(maps[key],channels[key],key,size,FORMATS[key])
    coverage=channel("coverage")
    visible=coverage>0
    ys,xs=np.nonzero(visible)
    bbox=[int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1] if len(xs) else None
    require(manifest["alpha_bbox"]==bbox,"coverage bounding box mismatch")
    for key in ("beauty","albedo","normal","emissive"):
        value=channel(key)
        require(np.array_equal(value[...,3],coverage),"alpha mismatch: "+key)
        if key=="normal":
            for start in range(0,len(xs),CHUNK):
                yy,xx=ys[start:start+CHUNK],xs[start:start+CHUNK]
                n=value[yy,xx,:3].astype(np.float64)/127.5-1
                require(np.all(np.abs(np.linalg.norm(n,axis=1)-1)<=.015),
                        "non-unit visible normal")
        del value
    require(not np.any(channel("height")[~visible]),"height outside coverage")
    parts=legend(manifest["parts"],"id")
    materials=legend(manifest["materials"],"name")
    lut=np.zeros(256,dtype=np.uint8)
    for code,part in parts.items():
        material=part["material_code"]
        require(type(material) is int and material in materials,"unknown part material")
        lut[code]=material
    ids=channel("part_ids")
    mid=channel("material_ids")
    require(np.array_equal(ids>0,visible) and np.array_equal(mid>0,visible) and
            np.array_equal(lut[ids],mid),"part/material ownership mismatch")
    for groups in manifest["mask_groups"].values():
        used=set()
        for members in groups.values():
            require(isinstance(members,list) and members and
                    all(type(c) is int and c in parts for c in members) and
                    len(set(members))==len(members) and not used.intersection(members),
                    "invalid semantic mask group")
            used.update(members)
    require((lit is None)==(lit_receipt is None),"incomplete lit receipt")
    if lit is not None:
        value=read(lit,{**lit_receipt,"color_space":"srgb"},"lit",size,FORMATS["beauty"])
        require(np.array_equal(value[...,3],coverage),"lit alpha mismatch")
