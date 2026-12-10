"""Shared object model architecture and explicit graph decoding policies."""
import numpy as np
from .object_vector import (SCHEMA, MAX_PARTS, FIELDS, HEADS, INPUT_WIDTH,
                            MATERIAL_NAMES, validate_attrs)

MODEL_SCHEMA = "A7_OBJECT_MLP_V1"
HIDDEN = 128
POLICIES = ("raw", "topology")

def support_key(attrs):
    validate_attrs(attrs)
    return attrs["category"], attrs["variant"], tuple(attrs["materials"])

def weight_shapes():
    sizes = {"body.0": (HIDDEN, INPUT_WIDTH), "body.2": (HIDDEN, HIDDEN),
             "count": (MAX_PARTS-1, HIDDEN), "light": (2, HIDDEN),
             "values": (MAX_PARTS*len(FIELDS), HIDDEN),
             "contacts": (MAX_PARTS*2, HIDDEN)}
    sizes.update({"categorical."+k: (MAX_PARTS*n, HIDDEN) for k,n in HEADS.items()})
    return {name+suffix: shape if suffix == ".weight" else (shape[0],)
            for name,shape in sizes.items() for suffix in (".weight",".bias")}

def decode_heads(attrs, heads, policy="raw"):
    """Decode scores only; no target, template, contact search or retry."""
    validate_attrs(attrs)
    if policy not in POLICIES:
        raise ValueError("unknown graph decoding policy")
    expected = {"count": (MAX_PARTS-1,), "light": (2,),
                "values": (MAX_PARTS,len(FIELDS)), "contacts": (MAX_PARTS,2),
                **{k:(MAX_PARTS,n) for k,n in HEADS.items()}}
    if set(heads) != set(expected):
        raise ValueError("invalid prediction heads")
    p = {k: np.asarray(v) for k,v in heads.items()}
    if any(p[k].shape != shape or not np.isfinite(p[k]).all() for k,shape in expected.items()):
        raise ValueError("invalid or nonfinite prediction heads")
    count = int(p["count"].argmax())+2
    parts = []
    changes = 0
    for i in range(count):
        slot = {k:int(p[k][i].argmax()) for k in HEADS}
        if i == 0:
            slot["parent"] = 0
        if policy == "topology":
            legal = {"role": [j for j in range(HEADS["role"]) if j not in {s["role"] for s in parts}],
                     "parent": list(range(1,i+1)) if i else [0],
                     "material": [j for j,m in enumerate(MATERIAL_NAMES) if m in attrs["materials"]]}
            for k,ids in legal.items():
                if not ids:
                    raise ValueError("no legal categorical choice")
                best = ids[int(p[k][i,ids].argmax())]
                changes += int(best != slot[k])
                slot[k] = best
        slot["values"] = p["values"][i].tolist()
        slot["contact"] = p["contacts"][i].tolist() if i else [0.,0.]
        parts.append(slot)
    return {"schema":SCHEMA,"light":p["light"].tolist(),"parts":parts}, changes
