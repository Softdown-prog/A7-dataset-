"""Compile static radial fans and shallow organic plates into native parts."""
from copy import deepcopy
from math import cos, sin, radians, dist, isfinite
from .volume_faceted import validate_rings


def number(v, lo, hi):
    return type(v) in (int, float) and lo <= v <= hi and isfinite(v)


def vector(v, lo, hi):
    return isinstance(v, list) and len(v) == 3 and all(number(x, lo, hi) for x in v)


def identity(v):
    return isinstance(v, str) and v.isascii() and v.isidentifier() and len(v) <= 48


def fan(spec):
    if not isinstance(spec, dict) or set(spec) != {'id','material','base','heading','spread','stem','radius','lengths','bend','links'}:
        raise ValueError('Invalid fan fields')
    name, mat, base = (spec[k] for k in ('id','material','base'))
    heading, spread, stem, radius, bend = (spec[k] for k in ('heading','spread','stem','radius','bend'))
    lengths, links = spec['lengths'], spec['links']
    if (not identity(name) or not identity(mat) or not vector(base,-20,20) or
            not number(heading,-360,360) or not number(spread,30,150) or
            not number(stem,.05,3) or not number(radius,.02,.2) or not number(bend,-.5,.5) or
            not isinstance(lengths,list) or not 3<=len(lengths)<=12 or
            any(not number(v,.2,3) for v in lengths) or type(links) is not bool):
        raise ValueError('Invalid fan parameters')
    apex=[base[0],base[1],base[2]+stem]
    parts=[]; rays=[]
    def tube(suffix, points, radii):
        if any(not vector(p,-20,20) for p in points) or any(dist(a,b)<.005 for a,b in zip(points,points[1:])):
            raise ValueError('Fan path outside bounds or degenerate')
        parts.append({'id':name+'_'+suffix,'kind':'tube','material':mat,'points':points,'radii':radii,'sides':6})
    tube('stem',[base[:],apex[:]], [radius,radius*.75])
    h=radians(heading)
    for i,length in enumerate(lengths):
        a=radians(-spread/2+spread*i/(len(lengths)-1))
        points=[]
        for t in (0,.5,1):
            u=length*sin(a)*t*(.7+.3*t); v=bend*t*t
            points.append([round(apex[0]+u*cos(h)-v*sin(h),9),round(apex[1]+u*sin(h)+v*cos(h),9),round(apex[2]+length*cos(a)*t,9)])
        points[0]=apex[:]
        tube(f'ray{i}',points,[radius*.65,radius*.4,radius*.15]); rays.append(points)
    if links:
        for i in range(len(rays)-1):
            tube(f'link{i}',[rays[i][1][:],rays[i+1][1][:]],[radius*.22]*2)
    return parts


def plate(spec):
    if not isinstance(spec,dict) or set(spec)!={'id','material','center','radii','rotation','outline'}:
        raise ValueError('Invalid plate fields')
    if (not identity(spec['id']) or not identity(spec['material']) or not vector(spec['center'],-20,20)
            or not vector(spec['radii'],.01,10) or not vector(spec['rotation'],-360,360)):
        raise ValueError('Invalid plate geometry')
    x,y,z=spec['radii']
    if z>min(x,y)*.35:
        raise ValueError('Plate thickness exceeds shallow profile limit')
    outline=spec['outline']
    if not isinstance(outline,list) or not 5<=len(outline)<=16 or any(not number(v,.2,1) for v in outline):
        raise ValueError('Invalid plate outline')
    rings=[{'z':height,'radial':[round(v*scale,9) for v in outline]} for height,scale in [(-1,.65),(-.35,.95),(.35,1),(1,.85)]]
    validate_rings(rings)
    return {k:deepcopy(spec[k]) for k in ('id','material','center','radii','rotation')} | {'kind':'faceted','rings':rings}


def compile_form(form):
    if not isinstance(form,dict) or set(form)!={'contract','recipe','fans','plates'} or form['contract']!='A7_STATIC_ORGANIC_FORM_V1':
        raise ValueError('Unsupported organic form')
    recipe=deepcopy(form['recipe'])
    if (not isinstance(recipe,dict) or recipe.get('contract')!='A7_VOLUMETRIC_V1' or 'rig' in recipe
            or not isinstance(recipe.get('parts'),list) or not isinstance(recipe.get('materials'),dict)):
        raise ValueError('Expected static native recipe base')
    fans,plates=form['fans'],form['plates']
    if not isinstance(fans,list) or not isinstance(plates,list) or len(fans)>8 or len(plates)>32 or not (fans or plates):
        raise ValueError('Invalid organic assembly count')
    new=[p for f in fans for p in fan(f)]+[plate(p) for p in plates]
    if any(p['material'] not in recipe['materials'] for p in new):
        raise ValueError('Unknown organic material')
    recipe['parts'].extend(new)
    ids=[p['id'] for p in recipe['parts']]
    if len(ids)>256 or len(ids)!=len(set(ids)):
        raise ValueError('Part budget or duplicate ID')
    return recipe
