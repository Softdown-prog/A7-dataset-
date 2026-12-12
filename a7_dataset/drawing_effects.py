"""Reserved effect families. Discovery only; none is executable yet."""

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
        {"id":ident,"label":label,"status":"planned","executable":False,
         "proposed_parameters":list(params)}
        for ident,label,params in _FAMILIES],
        "planned_outputs":["editable_scene","typescript","png_rgba","animation_frames"],
        "execution_available":False}
