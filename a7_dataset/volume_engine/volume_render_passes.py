"""Aligned native-resolution passes captured from the opaque mesh Z-buffer."""
import base64
import math
import platform

import numpy as np
import PIL

from .. import __version__
from ..batch import digest, json_bytes
from ..maps import encode
from ..render_passes import SCHEMA, CHANNELS
from . import volumetric as volume
from .volume_masks import groups as mask_groups

BACKEND = "volume-zbuffer-v1"


def capabilities():
    return {"schema": SCHEMA, "backend": BACKEND,
            "endpoint": "/api/v1/volume-render-passes-preview",
            "sizeRange": [32, volume.MAX_FRAME_SIZE], "supersample": 1,
            "directions": list(volume.DIRECTIONS), "unavailable": ["height"],
            "idFormat": "L16", "static_only": True,
            "persistent": False, "training": False}


def _rgb8(values):
    return tuple(round(max(0., min(255., v))) for v in values)


def _linear(v):
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def _srgb(v):
    return 12.92*v if v <= .0031308 else 1.055*v**(1/2.4)-.055


def _emission(rgb, strength):
    # The legacy beauty shader is artistic (sRGB arithmetic); the separate
    # exported signal uses a linear intensity multiplier on its emission tint.
    return _rgb8(255*_srgb(_linear(v/255)*strength) for v in rgb)


def _interval(recipe, triangles, requested):
    target = recipe["camera"]["target"]
    if requested is None:
        # One conservative interval for all four static views. Not fitted to pixels.
        radius = max(math.dist(p, target) for _, _, vs in triangles for p in vs)
        radius = max(radius, 1e-6)
        if not math.isfinite(radius):
            raise ValueError("nonfinite mesh depth interval")
        return [-radius, radius], "static_mesh_bounding_sphere"
    if (not isinstance(requested, list) or len(requested) != 2
            or any(type(v) not in (int,float) or not math.isfinite(v) for v in requested)
            or not requested[0] < requested[1]
            or not math.isfinite(requested[1]-requested[0])):
        raise ValueError("expected finite increasing depth_range")
    # Validate against geometry in all supported directions, including hidden
    # surfaces. Caller can reuse this interval across poses in a future adapter.
    elev = math.radians(recipe["camera"]["elevation"])
    lo, hi = requested
    for angle in volume.DIRECTIONS.values():
        az = math.radians(angle)
        toward = (math.sin(az)*math.cos(elev), -math.cos(az)*math.cos(elev), math.sin(elev))
        for _, _, vs in triangles:
            for p in vs:
                z = volume.dot(volume.sub(p,target),toward)
                if not lo-1e-9 <= z <= hi+1e-9:
                    raise ValueError("depth_range excludes mesh geometry")
    return list(requested), "explicit_shared_interval"


class Capture:
    def __init__(self, recipe, size, interval):
        self.size = size
        self.lo, self.hi = interval
        self.parts = {p["id"]: i+1 for i,p in enumerate(recipe["parts"])}
        self.materials = {m: i+1 for i,m in enumerate(sorted({p["material"] for p in recipe["parts"]}))}
        count = size*size
        self.albedo = np.zeros((count,4),dtype=np.uint8)
        self.normal = np.zeros((count,4),dtype=np.uint8)
        self.emissive = np.zeros((count,4),dtype=np.uint8)
        self.depth = np.zeros(count,dtype=np.uint16)
        self.part_ids = np.zeros(count,dtype=np.uint16)
        self.material_ids = np.zeros(count,dtype=np.uint16)

    def write(self, index, z, part, material, rgb, normal, modulation, emission,
              right, up, toward):
        self.albedo[index] = (*_rgb8(v*modulation for v in rgb),255)
        # Canvas Y points down; volume camera up points up.
        projected = (volume.dot(normal,right),-volume.dot(normal,up),volume.dot(normal,toward))
        self.normal[index] = (*_rgb8((v+1)*127.5 for v in projected),255)
        self.emissive[index] = (*_emission(rgb,emission),255)
        self.depth[index] = round(65535*max(0.,min(1.,(z-self.lo)/(self.hi-self.lo))))
        self.part_ids[index] = self.parts[part]
        self.material_ids[index] = self.materials[material]

    def arrays(self, beauty):
        s = self.size
        return {"beauty": np.asarray(beauty),
                "albedo": self.albedo.reshape(s,s,4),
                "normal": self.normal.reshape(s,s,4),
                "emissive": self.emissive.reshape(s,s,4),
                "camera_depth": self.depth.reshape(s,s),
                "coverage": self.albedo[:,3].reshape(s,s),
                "part_ids": self.part_ids.reshape(s,s),
                "material_ids": self.material_ids.reshape(s,s)}


def build(recipe, direction, size, *, depth_range=None, mask_spec=None):
    if not isinstance(recipe,dict) or not isinstance(direction,str) or direction not in volume.DIRECTIONS:
        raise ValueError("expected volume recipe and supported direction")
    if type(size) is not int or not 32 <= size <= volume.MAX_FRAME_SIZE:
        raise ValueError("invalid size")
    triangles = volume.mesh(recipe)
    if not triangles:
        raise ValueError("empty mesh")
    interval, source = _interval(recipe,triangles,depth_range)
    groups = mask_groups(recipe,mask_spec) if mask_spec is not None else {}
    return build_posed(recipe,triangles,direction,size,interval,source,groups,
                       mask_spec=mask_spec)


def build_posed(recipe, triangles, direction, size, interval, source, groups,
                *, mask_spec=None, shadow_map=None, frame=0, clip=None):
    """Internal adapter for validated, already posed geometry and shared range."""
    capture = Capture(recipe,size,interval)
    beauty = volume.render(recipe,triangles,direction,size,capture=capture,shadow_map=shadow_map)
    arrays = capture.arrays(beauty)
    if not np.array_equal(arrays["beauty"][...,3],arrays["coverage"]):
        raise ValueError("render pass coverage mismatch")
    payloads = {key: encode(value) for key,value in arrays.items()}
    bbox = beauty.getchannel("A").getbbox()
    manifest = {
        "schema": SCHEMA, "backend": BACKEND,
        "environment": {"generator": __version__, "python": platform.python_version(),
                        "numpy": np.__version__, "pillow": PIL.__version__},
        "recipe_sha256": digest(json_bytes(recipe)), "assetId": recipe.get("assetId"),
        "size": [size,size], "origin": "top_left", "pivot": None,
        "camera": recipe["camera"], "direction": direction, "frame": frame,
        "crop": [0,0,size,size], "alpha_bbox": list(bbox) if bbox else None,
        "coverage": "binary_opaque", "ownership": "nearest_z_strict_greater_first_tie",
        "normal": {"space": "projected_canvas", "axes": ["right","down","toward_camera"],
                   "encoding": "(n+1)/2", "source": "visible_shading_normal_with_relief"},
        "camera_depth": {"range": interval, "units": "model_units",
                         "encoding": "uint16_unorm", "source": source,
                         "meaning": "projection_relative_to_camera_target_larger_is_nearer"},
        "emission": {"source": "material_profile_emission",
                     "encoding": "srgb_of_linear_tint_times_intensity",
                     "legacy_beauty_is_not_pbr": True},
        "parts": [{"code": capture.parts[p["id"]], "id": p["id"],
                   "material_code": capture.materials[p["material"]]} for p in recipe["parts"]],
        "materials": [{"code": code,"name": name} for name,code in capture.materials.items()],
        "mask_groups": {family: {name: [capture.parts[p] for p in members]
                                  for name,members in entries.items()}
                        for family,entries in groups.items()},
        "mask_spec_sha256": digest(json_bytes(mask_spec)) if mask_spec is not None else None,
        "status": "review_required", "art_approved": False,
        "training_approved": False, "runtime_promotion": False, "channels": {},
    }
    if clip is not None:
        manifest["clip"] = {"id": clip["id"], "sha256": digest(json_bytes(clip)),
                            "time": frame / (clip["frameCount"] if clip["loop"] else clip["frameCount"]-1),
                            "frame_duration_ms": clip["frameDurationMs"]}
    for key,(fmt,space) in CHANNELS.items():
        if key in ("part_ids","material_ids"):
            fmt = "L16"
        entry = {"available": key in payloads, "format": fmt, "color_space": space}
        if key in payloads:
            raw = payloads[key]
            entry.update({"path": key+".png","bytes": len(raw),"sha256": digest(raw)})
        else:
            entry["reason"] = "not_an_analytic_height_field"
        manifest["channels"][key] = entry
    return manifest,payloads


def preview(data):
    if (not isinstance(data,dict) or not {"recipe","direction","size"} <= data.keys()
            or data.keys()-{"recipe","direction","size","depth_range","mask_spec"}):
        raise ValueError("expected recipe, direction, size, optional depth_range and mask_spec")
    if ("depth_range" in data and data["depth_range"] is None
            or "mask_spec" in data and data["mask_spec"] is None):
        raise ValueError("omit optional fields rather than null")
    manifest,payloads = build(data["recipe"],data["direction"],data["size"],
                              depth_range=data.get("depth_range"),mask_spec=data.get("mask_spec"))
    return {"manifest": manifest,"recipe": data["recipe"],
            "images": {key: {"png_base64": base64.b64encode(raw).decode("ascii")}
                       for key,raw in payloads.items()}}
