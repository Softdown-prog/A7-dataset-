"""Typed worker registry. No user-supplied shell, imports, or paths."""
import ast
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]

def require(ok,message):
    if not ok:
        raise ValueError(message)

def validate(task,params):
    require(isinstance(params,dict),"expected parameter object")
    if task in ("index","tests"):
        require(not params,"unexpected parameters")
    elif task=="foundations":
        from a7_dataset.foundation_geometry import config
        config(params)
    elif task=="transforms":
        from a7_dataset.geometry_transforms import config
        config(params)
    elif task=="relations":
        from a7_dataset.geometry_relations import config
        config(params)
    elif task=="volume":
        from a7_dataset.geometry_volume import config
        config(params)
    elif task=="assemblies":
        from a7_dataset.geometry_assemblies import config
        config(params)
    elif task=="articulation":
        from a7_dataset.geometry_articulation import config
        config(params)
    elif task=="contours":
        from a7_dataset.geometry_contours import config
        config(params)
    elif task=="vegetation":
        from a7_dataset.geometry_vegetation import config
        config(params)
    elif task=="relief":
        from a7_dataset.geometry_relief import config
        config(params)
    elif task=="composition":
        from a7_dataset.geometry_composition import config
        config(params)
    elif task=="union_contours":
        from a7_dataset.geometry_union_contours import config
        config(params)
    elif task=="offsets":
        from a7_dataset.geometry_offsets import config
        config(params)
    elif task=="bezier_contacts":
        from a7_dataset.geometry_bezier_contacts import config
        config(params)
    elif task=="curved_cutouts":
        from a7_dataset.geometry_curved_cutouts import config
        config(params)
    elif task=="smoothing":
        from a7_dataset.geometry_smoothing import config
        config(params)
    elif task=="fantasy_bows":
        from a7_dataset.geometry_fantasy_bows import config
        config(params)
    elif task=="geometry":
        from a7_dataset.geometry_first import config
        require(set(params)=={"profiles","train_seeds","validation_seeds","count","size"},
                "invalid geometry parameters")
        config(params["profiles"],params["train_seeds"],params["validation_seeds"],
               params["count"],params["size"])
    elif task=="quality":
        require(set(params)=={"seed","size"} and type(params["seed"]) is int
                and type(params["size"]) is int and 64<=params["size"]<=256,
                "invalid quality parameters")
    else:
        raise ValueError("unknown worker task")
    return params

def write(path,value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,sort_keys=True,ensure_ascii=False,allow_nan=False)
        stream.write("\n")

def index(out):
    entries=[]
    for folder in ("a7_dataset","tests","workers"):
        for p in sorted((ROOT/folder).rglob("*.py")):
            if p.is_symlink() or not p.resolve().is_relative_to(ROOT):
                raise ValueError("unsafe index path")
            source=p.read_text(encoding="utf-8")
            tree=ast.parse(source)
            symbols=[{"name":n.name,"line":n.lineno,"kind":type(n).__name__}
                     for n in tree.body if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef))]
            entries.append({"path":p.relative_to(ROOT).as_posix(),
                            "lines":len(source.splitlines()),"symbols":symbols})
    write(out/"index.json",entries)
    return {"files":len(entries),"symbols":sum(len(e["symbols"]) for e in entries),
            "index":"index.json"}

def execute(task,params,out):
    validate(task,params)
    if task=="index":
        return index(out)
    if task=="tests":
        with (out/"unittest.log").open("xb") as log:
            p=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],
                             cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=False)
        if p.returncode:
            raise RuntimeError("unit tests failed; inspect unittest.log")
        return {"exit_code":p.returncode,"log":"unittest.log"}
    if task=="foundations":
        from a7_dataset import foundation_geometry as f
        payload=out/"corpus"
        meta=f.build(params,payload)
        checks={s:f.verify(payload,s) for s in f.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="transforms":
        from a7_dataset import geometry_transforms as t
        payload=out/"corpus"
        meta=t.build(params,payload)
        checks={s:t.verify(payload,s) for s in t.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="relations":
        from a7_dataset import geometry_relations as r
        payload=out/"corpus"
        meta=r.build(params,payload)
        checks={s:r.verify(payload,s) for s in r.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="volume":
        from a7_dataset import geometry_volume as v
        payload=out/"corpus"
        meta=v.build(params,payload)
        checks={s:v.verify(payload,s) for s in v.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="assemblies":
        from a7_dataset import geometry_assemblies as a
        payload=out/"corpus"
        meta=a.build(params,payload)
        checks={s:a.verify(payload,s) for s in a.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="articulation":
        from a7_dataset import geometry_articulation as a
        payload=out/"corpus"
        meta=a.build(params,payload)
        checks={s:a.verify(payload,s) for s in a.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="contours":
        from a7_dataset import geometry_contours as c
        payload=out/"corpus"
        meta=c.build(params,payload)
        checks={s:c.verify(payload,s) for s in c.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="vegetation":
        from a7_dataset import geometry_vegetation as v
        payload=out/"corpus"
        meta=v.build(params,payload)
        checks={s:v.verify(payload,s) for s in v.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="relief":
        from a7_dataset import geometry_relief as r
        payload=out/"corpus"
        meta=r.build(params,payload)
        checks={s:r.verify(payload,s) for s in r.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="composition":
        from a7_dataset import geometry_composition as c
        payload=out/"corpus"
        meta=c.build(params,payload)
        checks={s:c.verify(payload,s) for s in c.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="union_contours":
        from a7_dataset import geometry_union_contours as u
        payload=out/"corpus"
        meta=u.build(params,payload)
        checks={s:u.verify(payload,s) for s in u.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="offsets":
        from a7_dataset import geometry_offsets as o
        payload=out/"corpus"
        meta=o.build(params,payload)
        checks={s:o.verify(payload,s) for s in o.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="bezier_contacts":
        from a7_dataset import geometry_bezier_contacts as c
        payload=out/"corpus"
        meta=c.build(params,payload)
        checks={s:c.verify(payload,s) for s in c.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="curved_cutouts":
        from a7_dataset import geometry_curved_cutouts as c
        payload=out/"corpus"
        meta=c.build(params,payload)
        checks={s:c.verify(payload,s) for s in c.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="smoothing":
        from a7_dataset import geometry_smoothing as s
        payload=out/"corpus"
        meta=s.build(params,payload)
        checks={k:s.verify(payload,k) for k in s.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="fantasy_bows":
        from a7_dataset import geometry_fantasy_bows as b
        payload=out/"corpus"
        meta=b.build(params,payload)
        checks={s:b.verify(payload,s) for s in b.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="geometry":
        from a7_dataset import geometry_first as g
        payload=out/"corpus"
        meta=g.build(payload,params["train_seeds"],params["validation_seeds"],
                     params["count"],params["size"],params["profiles"])
        checks={s:g.verify(payload,s) for s in g.SPLITS}
        return {"count":meta["count"],"splits":checks,"corpus":"corpus/corpus.json"}
    if task=="quality":
        from a7_dataset import quality_review as q
        meta=q.review(out/"review",params["seed"],params["size"])
        return {"report":"review/review.json","art_approved":False,
                "result_schema":meta["schema"]}
    raise ValueError("unknown worker")

CATALOG={
    "index":"Index Python modules and top-level symbols for agents",
    "tests":"Run existing unit suite and retain logs",
    "foundations":"Generate and verify original Canvas geometry corpus",
    "transforms":"Generate and verify affine and Bezier relation corpus",
    "relations":"Generate and verify intersections and exact region algebra corpus",
    "volume":"Generate and verify convex volume and orthographic projection lessons",
    "assemblies":"Generate and verify semantic assemblies with extruded parts",
    "articulation":"Generate and verify planar skeletal pose lessons",
    "contours":"Generate and verify closed articulated cubic contours",
    "vegetation":"Generate and verify rooted plant hierarchies and closed contours",
    "relief":"Generate and verify 2.5D height surfaces and contours",
    "composition":"Generate and verify constrained planar scenes",
    "union_contours":"Generate and verify exact orthogonal union contour lessons",
    "offsets":"Generate and verify exact orthogonal expansion and contraction lessons",
    "bezier_contacts":"Generate and verify exact rational Bezier graph contacts",
    "curved_cutouts":"Generate and verify exact-area Bezier cutouts",
    "smoothing":"Generate and verify selective quadratic contour smoothing",
    "fantasy_bows":"Generate and verify decorative fantasy bow icon contours",
    "geometry":"Generate and verify geometry-first corpus",
    "quality":"Generate existing train-only quality review matrix",
}
