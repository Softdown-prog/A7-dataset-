"""Original synthetic material/contour study, not an approved game asset."""
from .scene import SCHEMA


def solid(r, g, b, a=255):
    return {"kind": "solid", "rgba": [r, g, b, a]}


def linear(start, end, colors):
    return {"kind": "linear", "start": start, "end": end,
            "stops": [{"at": i/(len(colors)-1), "rgba": c} for i,c in enumerate(colors)]}


def layer(ident, path, fill, stroke=None, clip=None):
    value = {"id": ident, "kind": "path", "path": path, "fill": fill,
             "stroke": stroke, "opacity": 1, "visible": True}
    if clip is not None:
        value["clip"] = clip
    return value


def shield():
    outer = [["M",.5,.08],["Q",.68,.22,.86,.24],["C",.85,.57,.75,.77,.5,.94],
             ["C",.25,.77,.15,.57,.14,.24],["Q",.32,.22,.5,.08],["Z"]]
    inner = [["M",.5,.16],["Q",.66,.28,.79,.3],["C",.76,.57,.67,.74,.5,.85],
             ["C",.33,.74,.24,.57,.21,.3],["Q",.34,.28,.5,.16],["Z"]]
    gem = [["M",.5,.3],["L",.66,.46],["L",.6,.65],["L",.5,.75],
           ["L",.4,.65],["L",.34,.46],["Z"]]
    edge = {"paint": solid(36,48,64), "width": 3}
    layers = [
        layer("steel", outer, linear([.2,.1],[.85,.9],
              [[234,242,248,255],[99,123,143,255],[208,226,230,255],[41,58,73,255]]), edge),
        layer("inlay", inner, {"kind":"radial","center":[.37,.35],"radius":.62,
              "stops":[{"at":0,"rgba":[91,190,194,255]},{"at":1,"rgba":[15,48,76,255]}]}, edge),
        layer("crystal", gem, linear([.3,.3],[.7,.7],
              [[183,255,249,255],[39,170,183,255],[17,71,108,255]]), edge),
        layer("facet_a", [["M",.5,.3],["L",.34,.46],["L",.51,.5],["Z"]],
              solid(204,255,246,220), clip=gem),
        layer("facet_b", [["M",.51,.5],["L",.66,.46],["L",.5,.75],["Z"]],
              solid(12,94,144,185), clip=gem),
        layer("facet_c", [["M",.34,.46],["L",.51,.5],["L",.5,.75],["L",.4,.65],["Z"]],
              solid(71,220,204,170), clip=gem),
    ]
    for side in (-1, 1):
        def x(v):
            return .5 + side*v
        curl = [["M",x(.05),.8],["C",x(.30),.67,x(.29),.43,x(.22),.4],
                ["C",x(.11),.35,x(.12),.5,x(.2),.46]]
        layers.append(layer("curl_left" if side < 0 else "curl_right", curl, None,
                            {"paint": solid(224,191,111), "width": 3}, clip=inner))
    return {"schema": SCHEMA, "size": 512, "layers": layers}
