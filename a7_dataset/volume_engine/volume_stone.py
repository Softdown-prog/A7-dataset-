"""Deterministic world-space stone surface cues; no geometric displacement."""
import math


def surface(point, normal, frequency, coverage=0):
    """Return bounded mineral variation and a slope-biased moss blend."""
    x,y,z = (v*frequency for v in point)
    warp = .55*math.sin(.43*y+.29*z)+.31*math.sin(.63*x-.47*z)
    seam = abs(math.sin(.71*x+.49*y-.62*z+warp))
    seam2 = abs(math.sin(-.39*x+.83*y+.27*z-.6*warp))
    crack = max(0.,1-seam/.12,1-seam2/.09)**2
    mineral = .45*math.sin(.31*x+.53*y+.47*z)+.25*math.sin(2.31*x-1.89*y+1.41*z)
    noise = max(-1.,min(1.,mineral-.65*crack))
    if not coverage:
        return noise,0.
    # Coverage is an artistic strength, not a guaranteed surface-area ratio.
    field = .5+.25*math.sin(.19*x+.31*y+.21*z)+.25*math.cos(.28*x-.23*y+.16*z)
    moss = coverage*max(0.,min(1.,(field-.36)/.44))*(.18+.82*max(0.,min(1.,normal[2])))
    return noise,moss


def tint(rgb, moss_rgb, amount):
    return tuple(a+(b-a)*amount for a,b in zip(rgb,moss_rgb))
