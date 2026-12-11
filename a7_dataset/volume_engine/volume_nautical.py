"""Compile bounded static chain and rope-coil forms to native parts."""
from copy import deepcopy
from math import cos, sin, radians, tau, isfinite


def number(v, lo, hi):
    return type(v) in (int, float) and lo <= v <= hi and isfinite(v)


def identity(v):
    return isinstance(v, str) and v.isascii() and v.isidentifier() and len(v) <= 48


def vector(v):
    return isinstance(v, list) and len(v) == 3 and all(number(x, -20, 20) for x in v)


def chain(spec):
    if not isinstance(spec, dict) or set(spec) != {'id','material','start','heading','count','radius','wire'}:
        raise ValueError('Invalid chain fields')
    name, mat, start, heading, count, r, wire = (spec[k] for k in ('id','material','start','heading','count','radius','wire'))
    if (not identity(name) or not identity(mat) or not vector(start) or not number(heading,-360,360)
            or type(count) is not int or not 2<=count<=32 or not number(r,.08,1)
            or not number(wire,.005,.16*r)):
        raise ValueError('Invalid chain geometry')
    h=radians(heading); result=[]
    for i in range(count):
        center=[round(start[0]+1.5*r*i*cos(h),9),round(start[1]+1.5*r*i*sin(h),9),start[2]]
        if not vector(center):
            raise ValueError('Chain center outside bounds')
        result.append({'id':f'{name}_link{i}','kind':'torus','material':mat,'center':center,
                       'majorRadius':r,'minorRadius':wire,'majorSegments':16,'minorSegments':8,
                       'rotation':[90*(i%2),0,heading]})
    return result


def coil(spec):
    if not isinstance(spec,dict) or set(spec)!={'id','material','center','heading','turns','radius','pitch','wire'}:
        raise ValueError('Invalid coil fields')
    name,mat,center,h,turns,r,pitch,wire=(spec[k] for k in ('id','material','center','heading','turns','radius','pitch','wire'))
    if (not identity(name) or not identity(mat) or not vector(center) or not number(h,-360,360)
            or type(turns) is not int or not 1<=turns<=3 or not number(r,.06,2)
            or not number(wire,.005,.15) or not number(pitch,4*wire,1)
            or r<4*wire or r+turns*pitch>3):
        raise ValueError('Invalid coil geometry')
    points=[]
    for i in range(16*turns+1):
        t=i/16; a=radians(h)+tau*t; radius=r+pitch*t
        p=[round(center[0]+radius*cos(a),9),round(center[1]+radius*sin(a),9),center[2]]
        if not vector(p):
            raise ValueError('Coil point outside bounds')
        points.append(p)
    return {'id':name,'kind':'tube','material':mat,'points':points,'radii':[wire]*len(points),'sides':8}


def compile_form(form):
    if not isinstance(form,dict) or set(form)!={'contract','recipe','chains','coils'} or form['contract']!='A7_STATIC_NAUTICAL_FORM_V1':
        raise ValueError('Unsupported nautical form')
    recipe=deepcopy(form['recipe'])
    if (not isinstance(recipe,dict) or recipe.get('contract')!='A7_VOLUMETRIC_V1' or 'rig' in recipe
            or not isinstance(recipe.get('parts'),list) or not isinstance(recipe.get('materials'),dict)):
        raise ValueError('Expected static native recipe base')
    chains,coils=form['chains'],form['coils']
    if not isinstance(chains,list) or not isinstance(coils,list) or len(chains)>8 or len(coils)>16 or not (chains or coils):
        raise ValueError('Invalid nautical assembly count')
    new=[p for c in chains for p in chain(c)]+[coil(c) for c in coils]
    if any(p['material'] not in recipe['materials'] for p in new):
        raise ValueError('Unknown nautical material')
    recipe['parts'].extend(new)
    ids=[p['id'] for p in recipe['parts']]
    if len(ids)>256 or len(ids)!=len(set(ids)):
        raise ValueError('Part budget or duplicate ID')
    return recipe
