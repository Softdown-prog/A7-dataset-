"""Effect discovery for experimental static natural and combat effects."""

SCHEMA = "A7_DRAWING_EFFECT_CATALOG_V1"
_FAMILIES = (
    ("slime", "Gosma", ("viscosity","surface_tension","lobes","translucency")),
    ("drip", "Escorridos e gotas", ("gravity","viscosity","attachment","length")),
    ("smoke", "Fumaça", ("density","turbulence","drift","dissipation")),
    ("fire", "Fogo", ("fuel","temperature","turbulence","rise")),
    ("water", "Água", ("flow","ripples","reflection","translucency")),
    ("sword_trail", "Rastro de espada", ("path","width","fade","duration")),
    ("projectile", "Projétil", ("direction","speed","trail","duration")),
    ("orb", "Orbe", ("radius","core","glow","pulse")),
)

_STATIC = {"slime":("slime_static","A7_DRAWING_SLIME_V1"),
           "drip":("drip_static","A7_DRAWING_DRIP_V1"),
           "water":("water_static","A7_DRAWING_WATER_V1"),
           "smoke":("smoke_static","A7_DRAWING_SMOKE_V1"),
           "fire":("fire_static","A7_DRAWING_FIRE_V1"),
           "sword_trail":("sword_trail_static","A7_DRAWING_SWORD_TRAIL_V1"),
           "projectile":("projectile_static","A7_DRAWING_PROJECTILE_V1"),
           "orb":("orb_static","A7_DRAWING_ORB_V1")}


def catalog():
    return {"schema":SCHEMA,"families":[
        {"id":ident,"label":label,
         "status":"experimental_static" if ident in _STATIC else "planned",
         "executable":ident in _STATIC,
         "proposed_parameters":list(params),
         **({"job_kind":_STATIC[ident][0],"recipe_schema":_STATIC[ident][1],
             "animation_available":False,"review_required":True} if ident in _STATIC else {})}
        for ident,label,params in _FAMILIES],
        "planned_outputs":["editable_scene","typescript","png_rgba","animation_frames"],
        "execution_available":True}
