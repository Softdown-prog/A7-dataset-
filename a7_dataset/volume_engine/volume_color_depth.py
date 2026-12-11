"""Explicit RGB565 color simulation for RGBA PNG; no loss of alpha."""
from PIL import Image


def _levels(bits):
    maximum = (1 << bits) - 1
    return [round(round(v*maximum/255)*255/maximum) for v in range(256)]


def rgb565(image):
    if image.mode != "RGBA":
        raise ValueError("RGB565 preview requires RGBA")
    r, g, b, a = image.split()
    return Image.merge("RGBA", (r.point(_levels(5)), g.point(_levels(6)),
                                b.point(_levels(5)), a))


def indexed256(image):
    """Controlled 255 opaque colors + one transparent index; binary alpha only."""
    if image.mode != "RGBA" or any(a not in (0,255) for a in image.getchannel("A").getdata()):
        raise ValueError("Indexed baseline requires binary alpha")
    palette = image.convert("RGB").quantize(colors=255, dither=Image.Dither.NONE)
    colors = palette.getpalette()
    palette.putpalette(colors + [0]*(768-len(colors)))
    palette.paste(255, mask=image.getchannel("A").point(lambda a: 255-a))
    palette.info["transparency"] = 255
    return palette
