"""Compile authored timber and tapered splinters to native faceted parts."""
from copy import deepcopy
from math import cos, sin, radians, sqrt, isfinite


def number(v, lo, hi):
    return type(v) in (int, float) and lo <= v <= hi and isfinite(v)


def identifier(v):
    return isinstance(v, str) and v.isascii() and v.isidentifier() and len(v) <= 48


def beam(spec):
    if not isinstance(spec, dict) or set(spec) != {'id','material','center','length','width','thickness','heading','tilt','splinters'}:
        raise ValueError('Invalid timber fields')
    name, mat, center = (spec[k] for k in ('id','material','center'))
    length, width, thickness, heading, tilt = (spec[k] for k in ('length','width','thickness','heading','tilt'))
    splinters=spec['splinters']
    if (not identifier(name) or not identifier(mat) or not isinstance(center,list) or len(center)!=3
            or any(not number(v,-20,20) for v in center) or not number(length,.1,10)
            or not number(width,.03,2) or not number(thickness,.02,1) or length<2*width or thickness>width
            or not number(heading,-360,360) or not number(tilt,-80,80)
            or not isinstance(splinters,list) or len(splinters)>8):
        raise ValueError('Invalid timber geometry')
    h,t=radians(heading),radians(tilt)
    axis=(cos(h)*cos(t),sin(h)*cos(t),sin(t))
    cross=(-sin(h),cos(h),0)
    rotation=[90-tilt,0,heading+90]
    outline=[1/sqrt(2) if i%2==0 else 1 for i in range(8)]
    def part(pid,c,l,w,d,scales):
        if any(not number(v,-20,20) for v in c):
            raise ValueError('Timber part center outside bounds')
        return {'id':pid,'kind':'faceted','material':mat,'center':c,
                'radii':[w/sqrt(2),d/sqrt(2),l/2],'rotation':rotation[:],
                'rings':[{'z':z,'radial':[v*scale for v in outline]} for z,scale in scales]}
    result=[part(name,list(center),length,width,thickness,[(-1,1),(1,1)])]
    occupied={-1:[],1:[]}
    for i,s in enumerate(splinters):
        if not isinstance(s,dict) or set(s)!={'end','offset','width','length'}:
            raise ValueError('Invalid splinter fields')
        end,offset,w,l=(s[k] for k in ('end','offset','width','length'))
        if (type(end) is not int or end not in (-1,1) or not number(offset,-1,1)
                or not number(w,.1,.6) or abs(offset)+w>1 or not number(l,.05,.5)):
            raise ValueError('Invalid splinter placement')
        interval=(offset-w,offset+w)
        if any(max(a,interval[0])<min(b,interval[1])-1e-9 for a,b in occupied[end]):
            raise ValueError('Overlapping splinter roots')
        occupied[end].append(interval)
        extension=l*length
        # Root overlaps the end of the intact beam by 20% of extension.
        span=extension*1.2
        along=end*(length/2+extension*.4)
        c=[center[k]+axis[k]*along+cross[k]*offset*width/2 for k in range(3)]
        profile=[(-1,1),(1,.12)] if end==1 else [(-1,.12),(1,1)]
        result.append(part(f'{name}_split{i}',c,span,width*w,thickness*.85,profile))
    return result


def compile_form(form):
    if not isinstance(form,dict) or set(form)!={'contract','recipe','timbers'} or form['contract']!='A7_STATIC_TIMBER_FORM_V1':
        raise ValueError('Unsupported timber form')
    recipe=deepcopy(form['recipe'])
    if (not isinstance(recipe,dict) or recipe.get('contract')!='A7_VOLUMETRIC_V1' or 'rig' in recipe
            or not isinstance(recipe.get('parts'),list) or not isinstance(recipe.get('materials'),dict)):
        raise ValueError('Expected static native recipe base')
    timbers=form['timbers']
    if not isinstance(timbers,list) or not 1<=len(timbers)<=32:
        raise ValueError('Expected 1..32 timbers')
    for timber in timbers:
        parts=beam(timber)
        if parts[0]['material'] not in recipe['materials']:
            raise ValueError('Unknown timber material')
        recipe['parts'].extend(parts)
    ids=[p['id'] for p in recipe['parts']]
    if len(ids)>256 or len(ids)!=len(set(ids)):
        raise ValueError('Part budget or duplicate ID')
    return recipe
