"""Render actual normalized Canvas paths as an SVG comparison, no dependencies."""
import argparse
import math
from pathlib import Path
from xml.etree.ElementTree import Element,SubElement,tostring
from .foundation_geometry import require
from . import geometry_organic_silhouettes as v4

OPS={"moveTo":("M",2),"lineTo":("L",2),"quadraticCurveTo":("Q",4),
     "bezierCurveTo":("C",6),"closePath":("Z",0)}
COLORS={
    "bone_tube":"#416d56","joint_disk":"#416d56","head":"#58835d",
    "muzzle":"#84a575","eye":"#e5c36a","crest":"#9d6847",
    "horn_left":"#bc9b72","horn_right":"#bc9b72","ridge":"#9d6847",
    "stem":"#846347","branch":"#846347","twig":"#846347","root":"#846347",
    "joint":"#846347","leaf":"#6eae67","cluster_leaf":"#50904c",
    "canopy_lobe":"#357748",
}
ORDER={"canopy_lobe":1,"crest":1,"horn_left":1,"horn_right":1,"ridge":1,
       "head":2,"muzzle":3,"leaf":3,"cluster_leaf":4,"eye":5}

def path_data(p):
    require(p.get("schema")=="A7_CANVAS_GEOMETRY_V1" and
            p.get("coordinates")=="normalized_xy_y_down","unsupported program")
    cmds=p["commands"]
    require(bool(cmds) and cmds[0]["op"]=="moveTo" and cmds[-1]["op"]=="closePath","open path")
    result=[]
    for c in cmds:
        require(c["op"] in OPS,"unsupported command")
        op,n=OPS[c["op"]];args=c["args"]
        require(len(args)==n and all(type(v) in (int,float) and math.isfinite(v)
                                     and 0<=v<=1 for v in args),"invalid path operands")
        result.append(op+(" "+" ".join(format(v,".17g") for v in args) if n else ""))
    return " ".join(result)

def render(result,view="posed",size=320):
    require(view in ("rest","posed") and type(size) is int and 128<=size<=1024,"invalid preview size")
    domain=result["candidate"]["target"]["domain"]
    field=view+"_parts" if domain=="monster" else "parts"
    stages=[("V1",result["baseline"]["target"]),
            ("V3",result["previous_candidate"]["target"]["geometry"]),
            ("V4",result["candidate"]["target"]["geometry"])]
    svg=Element("svg",{"xmlns":"http://www.w3.org/2000/svg","width":str(3*size),
                       "height":str(size+36),"viewBox":f"0 0 {3*size} {size+36}"})
    SubElement(svg,"rect",{"width":"100%","height":"100%","fill":"#eef0e8"})
    for i,(label,g) in enumerate(stages):
        text=SubElement(svg,"text",{"x":str(i*size+12),"y":"24","fill":"#26332a","font-size":"15"})
        text.text=label+" — "+result["candidate"]["target"]["family"]
        panel=SubElement(svg,"g",{"transform":f"translate({i*size} 36) scale({size})"})
        for p in sorted(g[field],key=lambda p:ORDER.get(p["kind"],0)):
            SubElement(panel,"path",{"d":path_data(p["program"]),
                       "fill":COLORS.get(p["kind"],"#687b63"),
                       "fill-rule":"nonzero","data-part":p["id"]})
    return tostring(svg,encoding="utf-8",xml_declaration=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--domain",required=True,choices=v4.FAMILIES)
    p.add_argument("--family",required=True)
    p.add_argument("--seed",required=True,type=int)
    p.add_argument("--index",required=True,type=int)
    p.add_argument("--view",choices=("rest","posed"),default="posed")
    p.add_argument("--size",type=int,default=320)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    try:
        raw=render(v4.compare(a.domain,a.family,a.seed,a.index),a.view,a.size)
        with a.output.open("xb") as f: f.write(raw)
    except (ValueError,OSError) as e: p.exit(2,f"preview rejected: {e}\n")

if __name__=="__main__": main()
