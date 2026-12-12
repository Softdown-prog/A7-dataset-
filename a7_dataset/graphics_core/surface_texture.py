"""Original deterministic pigment patterns, independent of light and geometry.

Coordinates are normalized canvas units. No external images, RNG state or
Python hash. Pattern filtering is approximate, not a physical material model.
"""
import math
import numpy as np
from . import scene as contract

KINDS = ("weave", "wood", "leather", "brushed_metal", "stone", "crystal", "slime")
CHUNK = 65536
# Conservative nominal detail multipliers for the approximate footprint filter.
DETAIL = {"weave": 2, "wood": 3, "leather": 3, "brushed_metal": 3,
          "stone": 3, "crystal": 3, "slime": 3}


def validate(spec):
    if spec is None:
        return
    contract.fields(spec, ("kind", "seed", "origin", "frequency", "angle_deg",
                           "strength", "low_rgb", "high_rgb"))
    contract.require(spec["kind"] in KINDS, "unknown pigment texture")
    seed = spec["seed"]
    contract.require(type(seed) is int and 0 <= seed <= 0xffffffff, "invalid texture seed")
    contract.point(spec["origin"])
    f = spec["frequency"]
    contract.require(isinstance(f, list) and len(f) == 2, "invalid texture frequency")
    for value in f:
        contract.number(value, 1, 64)
    contract.number(spec["angle_deg"], -360, 360)
    contract.number(spec["strength"], 0, 1)
    for key in ("low_rgb", "high_rgb"):
        rgb = spec[key]
        contract.require(isinstance(rgb, list) and len(rgb) == 3 and
                         all(type(v) is int and 0 <= v <= 255 for v in rgb),
                         "invalid texture pigment")


def _hash(x, y, seed):
    """Hash signed lattice coordinates modulo 2**32; independent of traversal."""
    mask = np.uint64(0xffffffff)
    x = x.astype(np.uint64) & mask
    y = y.astype(np.uint64) & mask
    h = ((x*np.uint64(0x8da6b343)) ^ (y*np.uint64(0xd8163841)) ^
         np.uint64(seed)) & mask
    h = ((h ^ (h >> np.uint64(16)))*np.uint64(0x7feb352d)) & mask
    h = ((h ^ (h >> np.uint64(15)))*np.uint64(0x846ca68b)) & mask
    h ^= h >> np.uint64(16)
    return h.astype(np.float64)/4294967295.0*2-1


def _noise(x, y, seed):
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    a, b = x-ix, y-iy
    a, b = a*a*(3-2*a), b*b*(3-2*b)
    n00, n10 = _hash(ix,iy,seed), _hash(ix+1,iy,seed)
    n01, n11 = _hash(ix,iy+1,seed), _hash(ix+1,iy+1,seed)
    return (1-b)*((1-a)*n00+a*n10)+b*((1-a)*n01+a*n11)


def pattern(spec, x, y):
    """Evaluate bounded pattern at any normalized coordinates (no sampling state)."""
    x, y = np.broadcast_arrays(np.asarray(x,dtype=float), np.asarray(y,dtype=float))
    ox, oy = spec["origin"]
    fx, fy = spec["frequency"]
    t = math.radians(spec["angle_deg"])
    c, s = math.cos(t), math.sin(t)
    u, v = fx*(c*(x-ox)+s*(y-oy)), fy*(-s*(x-ox)+c*(y-oy))
    seed = spec["seed"]
    phase = math.tau*(seed/4294967296.0)
    tau = math.tau
    kind = spec["kind"]
    n = _noise(u,v,seed)
    if kind == "weave":
        result = .72*np.sin(tau*u+phase)*np.sin(tau*v-phase)+.28*n
    elif kind == "wood":
        warp = _noise(u*.24,v*.65,seed ^ 0x9e3779b9)
        result = .76*np.sin(tau*(u+.42*warp)+phase)+.24*n
    elif kind == "leather":
        fine = _noise(2*u,2*v,seed ^ 0x85ebca6b)
        result = .60*n+.40*fine
    elif kind == "brushed_metal":
        streak = _noise(2*u,.22*v,seed ^ 0xc2b2ae35)
        result = .75*streak+.25*np.sin(tau*u+phase)
    elif kind == "stone":
        coarse = _noise(.4*u,.4*v,seed ^ 0x27d4eb2f)
        fine = _noise(2*u,2*v,seed ^ 0x165667b1)
        result = .50*coarse+.35*n+.15*fine
    elif kind == "crystal":
        warp = _noise(.5*u,.5*v,seed ^ 0x9e3779b9)
        vein = np.cos(tau*(.65*u+.35*v+.25*warp)+phase)
        result = .72*vein+.28*n
    elif kind == "slime":
        coarse = _noise(.45*u,.45*v,seed ^ 0xc2b2ae35)
        result = .65*coarse+.35*np.sin(tau*(.5*u+.5*v+.3*n)+phase)
    else:
        raise ValueError("unknown pigment texture")
    return np.clip(result,-1,1)


def detail_weight(spec, size):
    """Approximate attenuation of unresolved high frequency detail."""
    nominal = max(spec["frequency"])*DETAIL[spec["kind"]]
    return float(np.clip((size/nominal-1)/3,0,1))


def sampled_pattern(spec, x, y, size):
    """Four subpixel samples and documented resolution-dependent contrast."""
    weight = detail_weight(spec,size)
    if weight == 0:
        return np.zeros(np.broadcast_shapes(np.shape(x),np.shape(y)),dtype=np.float64)
    d = .25/size
    p = sum(pattern(spec,x+dx,y+dy) for dx in (-d,d) for dy in (-d,d))*.25
    return p*weight


def _linear(rgb):
    rgb = np.asarray(rgb,dtype=np.float64)/255
    return np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)


def _srgb(rgb):
    rgb = np.clip(rgb,0,1)
    value = np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    return np.rint(np.clip(value,0,1)*255).astype(np.uint8)


def apply(rgba, spec):
    """Return copy with pigment only changed. Work in bounded pixel chunks."""
    validate(spec)
    contract.require(isinstance(rgba,np.ndarray) and rgba.dtype==np.uint8
                     and rgba.ndim==3 and rgba.shape[2]==4
                     and rgba.shape[0]==rgba.shape[1] and rgba.shape[0]>0,
                     "expected square RGBA8 array")
    result = rgba.copy()
    if spec is None or spec["strength"] == 0:
        return result
    size = rgba.shape[0]
    ys,xs = np.nonzero(rgba[...,3])
    low,high = _linear(spec["low_rgb"]),_linear(spec["high_rgb"])
    strength = spec["strength"]
    for start in range(0,len(xs),CHUNK):
        yy,xx = ys[start:start+CHUNK],xs[start:start+CHUNK]
        p = (sampled_pattern(spec,(xx+.5)/size,(yy+.5)/size,size)+1)*.5
        target = low[None,:]+p[:,None]*(high-low)[None,:]
        base = _linear(rgba[yy,xx,:3])
        result[yy,xx,:3] = _srgb((1-strength)*base+strength*target)
    return result


def preset(kind, seed=729):
    """Editable original palette suggestions; no implicit material inference."""
    palettes = {
        "weave": ([92,31,51],[160,76,92],[22,22],0),
        "wood": ([81,43,24],[161,108,59],[13,4],0),
        "leather": ([70,42,30],[139,91,57],[20,20],0),
        "brushed_metal": ([94,108,126],[185,199,213],[24,4],90),
        "stone": ([79,84,86],[161,156,143],[10,10],0),
        "crystal": ([19,96,138],[81,205,220],[9,13],30),
        "slime": ([45,101,45],[117,187,85],[7,7],0),
    }
    contract.require(kind in KINDS,"unknown pigment texture")
    low,high,f,angle = palettes[kind]
    result = {"kind":kind,"seed":seed,"origin":[0,0],"frequency":f,
              "angle_deg":angle,"strength":.8,"low_rgb":low,"high_rgb":high}
    validate(result)
    return result
