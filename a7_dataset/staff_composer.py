"""Controlled Portuguese brief to editable staff composition and real PNG preview."""
import argparse
import base64
import json
from pathlib import Path
import re
import tempfile
import unicodedata

from . import foundation_authoring as author
from . import foundation_composition as composition


WOOD = {"escura": (76, 48, 39), "clara": (170, 112, 65)}
GEMS = {"azul": (54, 143, 209), "verde": (57, 163, 105), "roxo": (145, 85, 197)}
CROWNS = {"meia lua": "crescent", "anel": "ring", "forquilha": "fork"}
FILLER = set("desenhe crie monte um uma novo nova cajado de madeira com coroa vazada em e cristal suspenso por favor".split())


def parse_brief(text):
    """No guessing: require one explicit supported choice for each attribute."""
    if not isinstance(text, str) or not 1 <= len(text) <= 300:
        raise ValueError("informe uma descrição de até 300 caracteres")
    normalized = unicodedata.normalize("NFKD", text.casefold())
    normalized = "".join(c for c in normalized if not unicodedata.combining(c))
    words = re.findall(r"[a-z0-9]+", normalized)
    prompt = " ".join(words)
    if "cajado" not in words:
        raise ValueError("o piloto aceita apenas cajados")
    attrs = {}
    for attr, options in (("wood", WOOD), ("crown", CROWNS), ("gem", GEMS)):
        hits = [v for v in options if f" {v} " in f" {prompt} "]
        if len(hits) != 1:
            raise ValueError(f"indique uma opção de {attr}: {', '.join(options)}")
        attrs[attr] = hits[0]
    allowed = FILLER | set(" ".join(attrs.values()).split())
    if set(words) - allowed:
        raise ValueError("termos fora do piloto: " + ", ".join(sorted(set(words) - allowed)))
    return attrs


def _shape(family, **params):
    return author.solve({"family": family, "parameters": params})["program"]


def compose_staff(text, size=96):
    """Build the existing composition schema; no learned weights or external image."""
    brief = parse_brief(text)
    layers = []

    def layer(id_, family, rgb, **params):
        spec = {"id": id_, "family": family, "program": _shape(family, **params),
                "style": {"fill": [*rgb, 255], "stroke": None, "stroke_width": 0},
                "offset": [0, 0], "opacity": 1, "visible": True}
        layers.append(spec)
        return spec

    def circle(id_, color, x, y, r):
        return layer(id_, "circle", color, center=[x, y], radius=r)

    def cut(part, x, y, r):
        part["shape_boolean"] = {"operation": "difference",
            "operand": {"family": "circle", "program": _shape("circle", center=[x, y], radius=r)}}

    wood = WOOD[brief["wood"]]
    gem = GEMS[brief["gem"]]
    bronze, edge = (133, 83, 54), (227, 167, 94)

    layer("shaft", "rectangle", wood, origin=[.468, .426], width=.064, height=.469)
    layer("shaft_light", "rectangle", tuple(min(255,v+32) for v in wood),
          origin=[.478, .477], width=.022, height=.34)
    for name, y in (("collar", .421), ("heel", .848)):
        layer(name, "rectangle", bronze, origin=[.454, y], width=.092, height=.033)

    crown = CROWNS[brief["crown"]]
    if crown == "fork":
        for sign, name in ((-1, "left"), (1, "right")):
            layer(name+"_prong", "triangle", bronze,
                  vertices=[[.5,.465],[.5+sign*.16,.205],[.5+sign*.19,.36]])
        circle("crown_mount", edge, .5, .414, .052)
    else:
        cy, cut_y, cut_radius = ((.304,.195,.17) if crown=="crescent" else (.301,.301,.139))
        cut(circle("crown", bronze, .5, cy, .177), .5, cut_y, cut_radius)
        cut(circle("crown_edge", edge, .5, cy-.005, .164), .5, cut_y, cut_radius+.007)

    # Crystal is a separate shape centered in the open space, not a hole painted black.
    layer("crystal", "regular_polygon", gem, center=[.5,.242], radius=.073, angle=-1.57079632679, sides=6)
    shine = tuple(min(255, v+82) for v in gem)
    layer("crystal_facet", "triangle", shine,
          vertices=[[.5,.175],[.448,.211],[.5,.274]])
    return composition.validate({"schema": composition.SCHEMA, "size": size,
                                 "supersample": 4, "layers": layers})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("description")
    parser.add_argument("--size", type=int, default=96)
    parser.add_argument("--output", type=Path, required=True, help="new directory for the preview")
    args = parser.parse_args()
    try:
        result = composition.preview(compose_staff(args.description, args.size))
        if args.output.exists() or args.output.is_symlink():
            raise ValueError("a saída já existe")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        # Stage complete files first; mkdir is the no-clobber reservation.
        with tempfile.TemporaryDirectory(prefix=".staff-preview-", dir=args.output.parent) as stage:
            folder = Path(stage)
            image = result["image"]
            (folder/"staff.png").write_bytes(base64.b64decode(image.pop("png_base64"), validate=True))
            recipe = result.pop("recipe")
            (folder/"recipe.json").write_text(json.dumps(recipe, ensure_ascii=False, indent=2)+"\n",
                                               encoding="utf-8")
            result.update(composer="deterministic_geometry", learned_weights_used=False,
                          brief=parse_brief(args.description))
            (folder/"report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n",
                                               encoding="utf-8")
            args.output.mkdir()
            for item in folder.iterdir():
                item.replace(args.output/item.name)
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
