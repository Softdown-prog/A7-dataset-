"""World-space analytic bump normals, without displacement or extra meshes."""
import math

from .volume_geometry import normalize

PATTERNS = ("grooves", "hammered")
FIELDS = frozenset(("reliefPattern", "reliefStrength", "reliefFrequency"))


def validate_relief(profile):
    present=FIELDS.intersection(profile)
    if not present:
        return
    if present!=FIELDS or profile["reliefPattern"] not in PATTERNS:
        raise ValueError("Relief requires pattern, strength and frequency")
    for key,lo,hi in (("reliefStrength",0,.5),("reliefFrequency",.1,100)):
        v=profile[key]
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
            raise ValueError("Invalid "+key)


def gradient(point,pattern,frequency):
    """Gradient of a bounded analytic height field, scaled by 1/frequency.

    Unit-amplitude gradient bounds keep the maximum tangent perturbation
    independent of frequency. World-space phase is deterministic.
    """
    x,y,z=(v*frequency for v in point)
    if pattern=="grooves":
        wave=math.cos(.8*x+.6*z+.35)
        return (.8*wave,0.,.6*wave)
    if pattern=="hammered":
        # Sum of three standing waves; gradient magnitude <= 1.
        return (math.cos(x+.31)/math.sqrt(3),
                math.cos(y+1.17)/math.sqrt(3),
                math.cos(z+2.41)/math.sqrt(3))
    raise ValueError("Unknown relief pattern")


def perturb(point,normal,profile):
    strength=profile.get("reliefStrength",0)
    if not strength:
        return normal
    g=gradient(point,profile["reliefPattern"],profile["reliefFrequency"])
    along=sum(a*b for a,b in zip(g,normal))
    tangent=tuple(a-along*b for a,b in zip(g,normal))
    return normalize(tuple(n-strength*t for n,t in zip(normal,tangent)))
