"""Bounded, differentiable authored height functions in normalized canvas space."""
import math

import numpy as np

from . import scene as contract

MAX_TERMS = 16
KINDS = ("dome", "fold", "ripple")


def validate(height, interval):
    """Conservative analytic range, independent of raster or visible mask."""
    contract.fields(height, ("offset", "gradient", "relief"))
    offset = contract.number(height["offset"], -10, 10)
    gradient = height["gradient"]
    contract.require(isinstance(gradient, list) and len(gradient) == 2,
                     "invalid height gradient")
    dx, dy = [contract.number(v, -10, 10) for v in gradient]
    terms = height["relief"]
    contract.require(isinstance(terms, list) and len(terms) <= MAX_TERMS,
                     "invalid relief term count")
    lower = offset + min(0, dx) + min(0, dy)
    upper = offset + max(0, dx) + max(0, dy)
    for term in terms:
        contract.require(isinstance(term, dict), "invalid relief term")
        kind = term.get("kind")
        contract.require(kind in KINDS, "unknown relief kind")
        common = ("kind", "center", "radii", "angle_deg", "amplitude")
        contract.fields(term, common if kind == "dome" else common + ("frequency", "phase"))
        contract.point(term["center"])
        radii = term["radii"]
        contract.require(isinstance(radii, list) and len(radii) == 2, "invalid relief radii")
        for radius in radii:
            contract.number(radius, .02, 2)
        contract.number(term["angle_deg"], -360, 360)
        amplitude = contract.number(term["amplitude"], -2, 2)
        if kind == "dome":
            lower += min(0, amplitude)
            upper += max(0, amplitude)
        else:
            contract.number(term["frequency"], 1, 12)
            contract.number(term["phase"], -math.tau, math.tau)
            lower -= abs(amplitude)
            upper += abs(amplitude)
    lo, hi = interval
    contract.require(lower >= lo - 1e-12 and upper <= hi + 1e-12,
                     "relief exceeds declared conservative height range")
    return lower, upper


def evaluate(height, x, y):
    """Return z, dz/dx, dz/dy; x/y are selected normalized pixel centers.

    Compact support uses (max(1-q,0))**2. Both height and derivatives
    vanish continuously at q=1. No finite differences across layer edges.
    """
    x, y = np.broadcast_arrays(np.asarray(x, dtype=np.float64),
                               np.asarray(y, dtype=np.float64))
    dx, dy = height["gradient"]
    z = height["offset"] + dx*x + dy*y
    zx = np.full(x.shape, dx, dtype=np.float64)
    zy = np.full(x.shape, dy, dtype=np.float64)
    for term in height["relief"]:
        cx, cy = term["center"]
        rx, ry = term["radii"]
        angle = math.radians(term["angle_deg"])
        c, s = math.cos(angle), math.sin(angle)
        u = (c*(x-cx) + s*(y-cy))/rx
        v = (-s*(x-cx) + c*(y-cy))/ry
        q = u*u + v*v
        t = np.maximum(1-q, 0)
        envelope = t*t
        eu, ev = -4*u*t, -4*v*t
        kind = term["kind"]
        if kind == "dome":
            carrier, cu, cv = 1., 0., 0.
        else:
            omega = math.tau*term["frequency"]
            phase = term["phase"]
            if kind == "fold":
                theta = omega*u + phase
                carrier, cu, cv = np.sin(theta), omega*np.cos(theta), 0.
            else:
                theta = omega*q + phase
                carrier = np.cos(theta)
                derivative = -omega*np.sin(theta)
                cu, cv = 2*u*derivative, 2*v*derivative
        amp = term["amplitude"]
        z += amp*envelope*carrier
        zu = amp*(eu*carrier + envelope*cu)
        zv = amp*(ev*carrier + envelope*cv)
        zx += zu*c/rx - zv*s/ry
        zy += zu*s/rx + zv*c/ry
    return z, zx, zy


def normal_bytes(zx, zy):
    n = np.stack((-zx, -zy, np.ones_like(zx)), axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return np.rint(np.clip((n+1)*127.5, 0, 255)).astype(np.uint8)
