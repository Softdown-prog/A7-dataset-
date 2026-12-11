"""Panel-only authoring helpers for existing v2 contact recipes."""
from copy import deepcopy
import math

import numpy as np

from .composition import PANEL_STAFF_STUDY, assemble, number, validate_object
from .geometry import surface
from .materials import apply_material


def staff_study(seed, size):
    """Simple contact demo, not a catalog family or an approved asset."""
    light = [-.36, -.48, .8]
    parts = []
    specs = (
        ("haste", None, "capsule", "wood", .20, .058, .47),
        ("coroa", "haste", "ellipsoid", "metal", -.33, .18, .16),
        ("orbe", "coroa", "diamond", "stone", -.44, .091, .11),
    )
    for i, (id_, parent, formula, material, y, rx, ry) in enumerate(specs):
        primitive = apply_material(dict(formula=formula, size=size, center=[0., y],
            rx=rx, ry=ry, depth=.09, angle=0., light=light), material, seed+i)
        if id_ == "orbe":
            primitive["color"] = [92, 182, 219]
        parts.append(dict(id=id_, parent=parent, primitive=primitive))
    sockets = []
    masks = {p["id"]:surface(p["primitive"])[1] for p in parts}
    for p in parts[1:]:
        rows, cols = np.where(masks[p["id"]] & masks[p["parent"]])
        if not len(rows):
            raise ValueError("staff study has no shared contact")
        i = len(rows)//2
        sockets.append(dict(parent=p["parent"], child=p["id"],
                            pixel=[int(cols[i]), int(rows[i])]))
    return dict(formula=PANEL_STAFF_STUDY, version=2, size=size, depth=1., light=light,
                parts=parts, variant="standard", sockets=sockets)


def _project(point, old, new):
    """Transport the same primitive-local point through a radii/center edit."""
    dx, dy = (a-b for a,b in zip(point,old["center"]))
    c, s = math.cos(old["angle"]), math.sin(old["angle"])
    x = (c*dx+s*dy)*new["rx"]/old["rx"]
    y = (-s*dx+c*dy)*new["ry"]/old["ry"]
    return (new["center"][0]+c*x-s*y, new["center"][1]+s*x+c*y)


def _closest_contact(pm, cm, x, y):
    """Allow rasterization drift of at most two pixels, not a remote reattachment."""
    n = len(pm)
    xs = range(max(0, math.ceil(x-2)), min(n, math.floor(x+2)+1))
    ys = range(max(0, math.ceil(y-2)), min(n, math.floor(y+2)+1))
    nearby = [((xx-x)**2+(yy-y)**2, yy, xx) for yy in ys for xx in xs
              if pm[yy,xx] and cm[yy,xx] and (xx-x)**2+(yy-y)**2 <= 4]
    if not nearby:
        raise ValueError("encaixe perdido perto da âncora")
    _, yy, xx = min(nearby)
    return [xx, yy]


def resize_attached(recipe, part_id, radii):
    if not isinstance(recipe, dict) or recipe.get("version") != 2 or "sockets" not in recipe:
        raise ValueError("edição de encaixes exige receita de objeto V2")
    if not isinstance(part_id, str) or not isinstance(radii, dict) or not radii:
        raise ValueError("informe uma peça e os raios")
    if not set(radii) <= {"rx", "ry"} or not all(number(v,.025,.85) for v in radii.values()):
        raise ValueError("raios fora dos limites da receita")
    assemble(recipe)  # The old pose must already be valid.
    updated = deepcopy(recipe)
    old = {p["id"]:p["primitive"] for p in recipe["parts"]}
    new = {p["id"]:p["primitive"] for p in updated["parts"]}
    if part_id not in old:
        raise ValueError("peça desconhecida")
    if all(old[part_id][k] == v for k,v in radii.items()):
        return updated
    n = updated["size"]
    sockets = {s["child"]:s for s in updated["sockets"]}
    def point(socket):
        return tuple((v+.5)*2/n-1 for v in socket["pixel"])
    def shift(primitive, source, target):
        primitive["center"] = [q+(b-a) for q,a,b in zip(primitive["center"],source,target)]
    new[part_id].update(radii)
    if part_id in sockets:
        pivot = point(sockets[part_id])
        shift(new[part_id], _project(pivot,old[part_id],new[part_id]), pivot)
    preferred = {}
    for part in updated["parts"][1:]:
        cid, pid = part["id"], part["parent"]
        anchor = point(sockets[cid])
        target = _project(anchor,old[pid],new[pid]) if old[pid] != new[pid] else anchor
        if cid != part_id:
            shift(new[cid],anchor,target)
        if target != anchor:
            preferred[cid] = tuple((v+1)*n/2-.5 for v in target)
    validate_object(updated)
    masks = {pid:surface(primitive)[1] for pid,primitive in new.items()}
    for cid, (x,y) in preferred.items():
        socket = sockets[cid]
        socket["pixel"] = _closest_contact(masks[socket["parent"]], masks[cid], x,y)
    assemble(updated)  # Reject clipping, occlusion and loss of any original contact.
    return updated
