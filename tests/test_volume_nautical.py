from copy import deepcopy
from math import dist
import pytest
from a7_dataset.volume_engine.volume_nautical import chain, coil, compile_form


def chain_spec():
    return {'id':'chain','material':'iron','start':[0,0,.3],'heading':30,'count':5,'radius':.2,'wire':.03}


def coil_spec():
    return {'id':'rope','material':'rope','center':[0,0,.1],'heading':0,'turns':2,'radius':.2,'pitch':.14,'wire':.03}


def test_chain_alternates_and_preserves_spacing():
    spec=chain_spec(); before=deepcopy(spec); parts=chain(spec)
    assert parts==chain(spec) and spec==before and len(parts)==5
    assert [p['rotation'][0] for p in parts]==[0,90,0,90,0]
    assert all(p['rotation'][2]==30 and p['kind']=='torus' for p in parts)
    assert all(dist(a['center'],b['center'])==pytest.approx(.3) for a,b in zip(parts,parts[1:]))


def test_coil_turns_and_radial_spacing():
    spec=coil_spec(); p=coil(spec)
    assert p==coil(spec) and len(p['points'])==33
    assert p['points'][0]==[.2,0,.1]
    assert p['points'][16]==[.34,0,.1] and p['points'][32]==[.48,0,.1]
    assert min(dist(a,b) for a,b in zip(p['points'],p['points'][1:]))>0


@pytest.mark.parametrize('change',[{'wire':.05},{'count':True},{'start':[20,20,0]},{'heading':float('nan')}])
def test_invalid_chain(change):
    with pytest.raises(ValueError): chain(dict(chain_spec(),**change))


@pytest.mark.parametrize('change',[{'pitch':.08},{'turns':4},{'radius':.06}])
def test_invalid_coil(change):
    with pytest.raises(ValueError): coil(dict(coil_spec(),**change))


def test_compile_and_reject_duplicates():
    form={'contract':'A7_STATIC_NAUTICAL_FORM_V1','recipe':{'contract':'A7_VOLUMETRIC_V1','materials':{'iron':[90,90,90],'rope':[100,80,60]},'parts':[]},'chains':[chain_spec()],'coils':[coil_spec()]}
    before=deepcopy(form); assert len(compile_form(form)['parts'])==6 and form==before
    form['coils'].append(coil_spec())
    with pytest.raises(ValueError,match='duplicate'): compile_form(form)
    form=before; form['chains'][0]['material']='missing'
    with pytest.raises(ValueError,match='Unknown'): compile_form(form)
