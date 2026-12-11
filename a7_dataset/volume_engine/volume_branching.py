"""Compile explicit static branch trees to native tapered tube parts."""
from copy import deepcopy
from math import dist, isfinite


def identifier(value):
    return isinstance(value, str) and value.isascii() and value.isidentifier() and len(value) <= 64


def numeric(value, low, high):
    return type(value) in (int, float) and low <= value <= high and isfinite(value)


def expand(tree):
    if not isinstance(tree, dict) or set(tree) != {'id', 'material', 'sides', 'branches'}:
        raise ValueError('Invalid branch tree fields')
    name, material, sides, branches = (tree[k] for k in ('id', 'material', 'sides', 'branches'))
    if not identifier(name) or not identifier(material) or type(sides) is not int or not 6 <= sides <= 16:
        raise ValueError('Invalid branch tree identity or sides')
    if not isinstance(branches, list) or not 1 <= len(branches) <= 32:
        raise ValueError('Expected 1..32 branches')
    seen = {}; result = []
    for index, branch in enumerate(branches):
        if not isinstance(branch, dict) or set(branch) != {'id', 'parent', 'attach', 'points', 'radii'}:
            raise ValueError('Invalid branch fields')
        bid, parent, attach, points, radii = (branch[k] for k in ('id', 'parent', 'attach', 'points', 'radii'))
        if not identifier(bid) or bid in seen:
            raise ValueError('Invalid or duplicate branch ID')
        if (not isinstance(points, list) or not 2 <= len(points) <= 32 or
                any(not isinstance(p, list) or len(p) != 3 or any(not numeric(v, -20, 20) for v in p) for p in points)):
            raise ValueError('Invalid branch points')
        if (not isinstance(radii, list) or len(radii) != len(points) or
                any(not numeric(v, .005, 2) for v in radii) or
                any(b > a for a, b in zip(radii, radii[1:]))):
            raise ValueError('Invalid taper radii')
        if any(dist(a, b) < .001 for a, b in zip(points, points[1:])):
            raise ValueError('Degenerate branch segment')
        if index == 0:
            if parent is not None or attach is not None:
                raise ValueError('First branch must be the root')
        else:
            if not identifier(parent) or parent not in seen:
                raise ValueError('Parent must precede child')
            pp, rr = seen[parent]
            if type(attach) is not int or not 0 <= attach < len(pp) or points[0] != pp[attach]:
                raise ValueError('Child must start at declared parent node')
            if radii[0] > rr[attach]:
                raise ValueError('Child radius exceeds parent at attachment')
        seen[bid] = points, radii
        result.append({'id': name+'_'+bid, 'kind': 'tube', 'material': material,
                       'points': deepcopy(points), 'radii': list(radii), 'sides': sides})
    return result


def compile_form(form):
    if not isinstance(form, dict) or set(form) != {'contract', 'recipe', 'trees'} or form['contract'] != 'A7_STATIC_BRANCH_FORM_V1':
        raise ValueError('Unsupported static branch form')
    recipe = deepcopy(form['recipe'])
    if (not isinstance(recipe, dict) or recipe.get('contract') != 'A7_VOLUMETRIC_V1' or 'rig' in recipe or
            not isinstance(recipe.get('parts'), list) or not isinstance(recipe.get('materials'), dict)):
        raise ValueError('Expected static native recipe base')
    trees = form['trees']
    if not isinstance(trees, list) or not 1 <= len(trees) <= 8:
        raise ValueError('Expected 1..8 trees')
    for tree in trees:
        parts = expand(tree)
        if parts[0]['material'] not in recipe['materials']:
            raise ValueError('Unknown branch material')
        recipe['parts'].extend(parts)
    ids = [p['id'] for p in recipe['parts']]
    if len(ids) > 256 or len(set(ids)) != len(ids):
        raise ValueError('Part budget or duplicate ID')
    return recipe
