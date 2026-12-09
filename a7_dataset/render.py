"""CPU-only height-field shading and PNG export."""
from io import BytesIO
import numpy as np
from PIL import Image
from .geometry import surface
from .materials import appearance

def fields(recipe):
    if "parts" in recipe:
        from .composition import assemble
        height, mask, normals, _, _ = assemble(recipe)
        return height, mask, normals
    height, mask = surface(recipe)
    if not mask.any():
        raise ValueError("empty geometry")
    step = 2 / recipe["size"]
    dy, dx = np.gradient(height, step, step)
    normals = np.stack((-dx, -dy, np.ones_like(height)), axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    return height, mask, normals

def render(recipe):
    if "parts" in recipe:
        from .composition import assemble
        _, _, _, _, rgba = assemble(recipe, shaded=True)
        output = BytesIO()
        Image.fromarray(rgba).save(output, format="PNG", compress_level=6)
        return output.getvalue(), rgba
    height, mask, normals = fields(recipe)
    light = np.asarray(recipe["light"], dtype=np.float64)
    diffuse = np.clip(normals @ light, 0, 1)
    half = light + np.array([0., 0., 1.])
    half /= np.linalg.norm(half)
    albedo, exponent = appearance(recipe) if "material" in recipe else (recipe["color"], 24)
    shine = np.clip(normals @ half, 0, 1) ** exponent * recipe["specular"]
    shade = recipe["ambient"] + (1 - recipe["ambient"]) * diffuse
    rgb = np.rint(np.clip(shade[..., None] * albedo + shine[..., None] * 255, 0, 255)).astype(np.uint8)
    rgba = np.zeros((*mask.shape, 4), dtype=np.uint8)
    rgba[mask, :3] = rgb[mask]
    rgba[mask, 3] = 255
    image = Image.fromarray(rgba)
    output = BytesIO()
    image.save(output, format="PNG", compress_level=6)
    return output.getvalue(), rgba
