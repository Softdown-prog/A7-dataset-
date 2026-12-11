"""Original supervision maps; no external data or learned weights."""
from io import BytesIO
import numpy as np
from PIL import Image
from .render import fields

def encode(array):
    stream = BytesIO()
    Image.fromarray(array).save(stream, format="PNG", compress_level=6)
    return stream.getvalue()

def supervision_maps(recipe, *, visible_part_masks=False):
    labels = None
    if "parts" in recipe:
        from .composition import assemble
        height, mask, normals, labels, _ = assemble(recipe)
    else:
        height, mask, normals = fields(recipe)
    # Depth is normalized to the recipe's declared maximum height,
    # not to each image's sampled maximum; background is zero.
    depth = np.zeros(mask.shape, dtype=np.uint16)
    depth[mask] = np.rint(np.clip(height[mask] / recipe["depth"], 0, 1) * 65535).astype(np.uint16)
    normal = np.zeros((*mask.shape, 4), dtype=np.uint8)
    normal[mask, :3] = np.rint(np.clip((normals[mask] + 1) * 127.5, 0, 255)).astype(np.uint8)
    normal[mask, 3] = 255
    maps = {
        "mask": encode(mask.astype(np.uint8) * 255),
        "depth": encode(depth),
        "normal": encode(normal),
    }
    if labels is not None:
        maps["parts"] = encode(labels)
        if visible_part_masks:
            for index in range(1, len(recipe["parts"]) + 1):
                maps[f"part-{index}"] = encode((labels == index).astype(np.uint8) * 255)
    return maps
