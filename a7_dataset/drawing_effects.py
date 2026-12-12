"""Effect discovery; static slime is an experimental worker operator."""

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

def catalog():
    return {"schema":SCHEMA,"families":[
        {"id":ident,"label":label,
         "status":"experimental_static" if ident=="slime" else "planned",
         "executable":ident=="slime",
         "proposed_parameters":list(params),
         **({"job_kind":"slime_static","recipe_schema":"A7_DRAWING_SLIME_V1",
             "animation_available":False,"review_required":True} if ident=="slime" else {})}
        for ident,label,params in _FAMILIES],
        "planned_outputs":["editable_scene","typescript","png_rgba","animation_frames"],
        "execution_available":True}
