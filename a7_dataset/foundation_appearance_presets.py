"""Original, editable appearance presets; no automatic application or promotion."""
import json

from .volume_engine.volume_validation import validate_metadata

# The catalog is only a UI/API discovery aid. Recipes contain expanded values.
_CATALOG_JSON = "{\"contract\":\"A7_FOUNDATION_APPEARANCE_PRESETS_V1\",\"lighting\":[{\"id\":\"default_soft\",\"label\":\"Padrão nativo\",\"values\":{}},{\"id\":\"studio_front\",\"label\":\"Estúdio frontal suave\",\"values\":{\"direction\":[-0.25,-0.75,0.6],\"ambient\":0.55,\"diffuse\":0.45,\"specular\":0.2,\"shadows\":false}},{\"id\":\"side_contrast\",\"label\":\"Luz lateral com sombras\",\"values\":{\"direction\":[-0.85,-0.25,0.45],\"ambient\":0.27,\"diffuse\":0.73,\"specular\":0.3,\"shadows\":true}},{\"id\":\"top_down_hard\",\"label\":\"Luz superior marcada\",\"values\":{\"direction\":[-0.15,-0.25,0.95],\"ambient\":0.24,\"diffuse\":0.76,\"specular\":0.35,\"shadows\":true}},{\"id\":\"cave_dim\",\"label\":\"Ambiente escuro\",\"values\":{\"direction\":[0.25,-0.6,0.4],\"ambient\":0.18,\"diffuse\":0.32,\"specular\":0.16,\"shadows\":true}},{\"id\":\"bright_day\",\"label\":\"Dia claro\",\"values\":{\"direction\":[-0.45,-0.55,0.7],\"ambient\":0.5,\"diffuse\":0.72,\"specular\":0.18,\"shadows\":true}}],\"material\":[{\"id\":\"plain_soft\",\"label\":\"Superfície fosca\",\"values\":{\"texture\":\"plain\",\"roughness\":0.9,\"metallic\":0,\"saturation\":1}},{\"id\":\"stone_mossy\",\"label\":\"Pedra com musgo\",\"values\":{\"texture\":\"stone\",\"roughness\":0.88,\"frequency\":16,\"contrast\":0.22,\"saturation\":1.05,\"shadowAmbient\":0.22,\"mossCoverage\":0.35,\"mossColor\":[40,112,35]}},{\"id\":\"stone_clean\",\"label\":\"Pedra limpa\",\"values\":{\"texture\":\"stone\",\"roughness\":0.95,\"frequency\":20,\"contrast\":0.16,\"shadowAmbient\":0.12}},{\"id\":\"fabric_weave\",\"label\":\"Tecido tramado\",\"values\":{\"texture\":\"weave\",\"roughness\":1,\"frequency\":32,\"contrast\":0.12,\"saturation\":1.1}},{\"id\":\"metal_polished\",\"label\":\"Metal polido\",\"values\":{\"texture\":\"plain\",\"roughness\":0.23,\"metallic\":0.85,\"rimStrength\":0.08,\"rimPower\":4}},{\"id\":\"wood_grain\",\"label\":\"Madeira com veios\",\"values\":{\"texture\":\"grain\",\"roughness\":0.83,\"frequency\":13,\"contrast\":0.21,\"saturation\":1.08}},{\"id\":\"marble_clean\",\"label\":\"Mármore polido\",\"values\":{\"texture\":\"marble\",\"roughness\":0.28,\"frequency\":9,\"contrast\":0.17}},{\"id\":\"emissive_magic\",\"label\":\"Material emissivo\",\"values\":{\"texture\":\"plain\",\"roughness\":0.55,\"emission\":0.45,\"saturation\":1.3,\"rimStrength\":0.12,\"rimPower\":3}}]}"


def capabilities():
    catalog = json.loads(_CATALOG_JSON)
    for kind in ("lighting", "material"):
        for preset in catalog[kind]:
            metadata = {"contract": "A7_VOLUMETRIC_V1",
                        "materials": {"surface": [100, 100, 100]},
                        "camera": {"elevation": 35, "span": 2, "target": [0, 0, 0]}}
            if kind == "lighting":
                metadata["lighting"] = preset["values"]
            else:
                metadata["materialProfiles"] = {"surface": preset["values"]}
            validate_metadata(metadata)
    return catalog
