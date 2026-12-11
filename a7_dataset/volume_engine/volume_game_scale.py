"""Plan a consistent pixel scale and safe atlas frame from projected poses.

The target is the reference silhouette height, not the tile size. All poses
and views share the camera center and pixels per mesh unit. No per-frame
cropping, zoom or centering. The caller chooses scale, including large assets.
"""
import math

from .volumetric import DIRECTIONS, MAX_FRAME_SIZE, cross, dot, sub


def axes(camera, direction):
    az = math.radians(DIRECTIONS[direction])
    el = math.radians(camera["elevation"])
    right = (math.cos(az), math.sin(az), 0)
    toward = (math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el))
    return right, cross(toward, right)


def projected_bounds(camera, triangles):
    """World-unit bounds relative to the existing orthographic camera center."""
    points = {v for _, _, vertices in triangles for v in vertices}
    if not points:
        raise ValueError("Cannot plan scale for an empty pose")
    relative = [sub(v, camera["target"]) for v in points]
    bounds = {}
    for direction in DIRECTIONS:
        right, up = axes(camera, direction)
        xs = [dot(v, right) for v in relative]
        ys = [-dot(v, up) for v in relative]
        bounds[direction] = (min(xs), min(ys), max(xs), max(ys))
    return bounds


def plan_scale(camera, reference, poses, height_px, *, reference_direction="south",
               padding=4, max_size=MAX_FRAME_SIZE):
    """Return a camera override, common square frame and projected origin.

    Reference is an explicit grounded rest pose; other poses include all
    exported actions. The size cap is a renderer capability, not an asset
    size target. Fail clearly rather than shrink or clip oversized sprites.
    """
    if type(height_px) is not int or height_px < 1:
        raise ValueError("Expected positive integer reference height")
    if type(padding) is not int or padding < 1:
        raise ValueError("Expected positive integer padding")
    if type(max_size) is not int or not 32 <= max_size <= MAX_FRAME_SIZE:
        raise ValueError(f"Expected frame size limit 32..{MAX_FRAME_SIZE}")
    if reference_direction not in DIRECTIONS:
        raise ValueError("Unknown reference direction")
    ref = projected_bounds(camera, reference)
    heights = {d:b[3]-b[1] for d,b in ref.items()}
    height = heights[reference_direction]
    if not math.isfinite(height) or height <= 0:
        raise ValueError("Reference silhouette has no projected height")
    scale = height_px/height
    radius = max(abs(x) for b in ref.values() for x in b)
    for pose in poses:
        bounds = projected_bounds(camera, pose)
        radius = max(radius, max(abs(x) for b in bounds.values() for x in b))
    required = 2*(radius*scale + padding)
    size = max(32, 8*math.ceil(required/8))
    if size > max_size:
        raise ValueError(f"Required frame {size} exceeds renderer limit {max_size}; preserve requested scale")
    span = size/scale
    if not 0 < span <= 40:
        raise ValueError("Required camera span exceeds renderer range")
    adjusted = {**camera, "target":list(camera["target"]), "span":span}
    origin = sub((0,0,0), camera["target"])
    anchors = {}
    for direction in DIRECTIONS:
        right, up = axes(camera, direction)
        anchors[direction] = [size/2+dot(origin,right)*scale,
                              size/2-dot(origin,up)*scale]
    return {"contract":"A7_GAME_SCALE_V1", "size":size, "camera":adjusted,
            "referenceDirection":reference_direction, "targetHeightPx":height_px,
            "pixelsPerUnit":scale, "paddingPx":padding,
            "referenceHeightsPx":{d:v*scale for d,v in heights.items()},
            "groundOriginPx":anchors}
