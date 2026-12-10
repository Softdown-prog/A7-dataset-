"""Versioned refinement; same formula families and split assignments as V1."""
from . import organic_wood as legacy

SCHEMA="A7_ORGANIC_WOOD_RECIPE_V2"
FAMILIES=dict(legacy.FAMILIES)

def legacy_recipe(recipe):
    if not isinstance(recipe,dict) or recipe.get("schema")!=SCHEMA:
        raise ValueError("invalid wood V2 recipe")
    return legacy.validate({**recipe,"schema":legacy.SCHEMA})

def recipe_for(family,seed,size=96):
    return {**legacy.recipe_for(family,seed,size),"schema":SCHEMA}

def render(recipe):
    return legacy._render(legacy_recipe(recipe),refined=True)
