"""Optional Skia CPU rasterizer, isolated from the existing generators."""
from PIL import Image


def load():
    try:
        import skia
    except (ImportError, OSError) as exc:
        raise ValueError("Skia unavailable; install requirements-graphics.txt and native libraries") from exc
    return skia


def _path(skia, commands, size, rule):
    result = skia.Path()
    result.setFillType(skia.PathFillType.kEvenOdd if rule == "even_odd"
                       else skia.PathFillType.kWinding)
    for op, *args in commands:
        method = {"M": result.moveTo, "L": result.lineTo, "Q": result.quadTo,
                  "C": result.cubicTo, "Z": result.close}[op]
        method(*(v * size for v in args))
    return result


def _color(skia, rgba):
    r, g, b, a = rgba
    return skia.ColorSetARGB(a, r, g, b)


def _paint(skia, spec, size, width=None):
    p = skia.Paint(AntiAlias=True)
    if width is not None:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(width)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    if spec["kind"] == "solid":
        p.setColor(_color(skia, spec["rgba"]))
    else:
        colors = [_color(skia, s["rgba"]) for s in spec["stops"]]
        positions = [s["at"] for s in spec["stops"]]
        def point(key):
            return skia.Point(*(v * size for v in spec[key]))
        if spec["kind"] == "linear":
            shader = skia.GradientShader.MakeLinear(
                [point("start"), point("end")], colors, positions, skia.TileMode.kClamp)
        else:
            shader = skia.GradientShader.MakeRadial(
                point("center"), spec["radius"] * size, colors, positions, skia.TileMode.kClamp)
        if shader is None:
            raise ValueError("unable to construct gradient")
        p.setShader(shader)
    return p


def rasterize(skia, layer, size):
    surface = skia.Surface(size, size)
    canvas = surface.getCanvas()
    canvas.clear(skia.ColorTRANSPARENT)
    if "clip" in layer:
        canvas.clipPath(_path(skia, layer["clip"], size, "even_odd"), doAntiAlias=True)
    path = _path(skia, layer["path"], size, layer.get("fill_rule", "even_odd"))
    if layer["fill"] is not None:
        canvas.drawPath(path, _paint(skia, layer["fill"], size))
    if layer["stroke"] is not None:
        stroke = layer["stroke"]
        canvas.drawPath(path, _paint(skia, stroke["paint"], size, stroke["width"]))
    pixels = surface.makeImageSnapshot().toarray(
        colorType=skia.ColorType.kRGBA_8888_ColorType,
        alphaType=skia.AlphaType.kUnpremul_AlphaType)
    return Image.fromarray(pixels).copy()
