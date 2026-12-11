from copy import deepcopy
import pytest
from a7_dataset.volume_engine.volume_timber import beam, compile_form
from a7_dataset.volume_engine.volume_faceted import faceted


def timber():
    return {'id':'plank','material':'wood','center':[0,0,.3],'length':2,'width':.4,'thickness':.1,
            'heading':0,'tilt':0,'splinters':[{'end':1,'offset':-.5,'width':.3,'length':.2},
                                             {'end':-1,'offset':.5,'width':.3,'length':.1}]}


def test_geometry_and_determinism():
    s=timber(); before=deepcopy(s); parts=beam(s)
    assert s==before and parts==beam(s) and len(parts)==3
    assert parts[1]['center']==pytest.approx([1.16,-.1,.3])
    assert parts[2]['center']==pytest.approx([-1.08,.1,.3])
    assert parts[1]['rings'][1]['radial'][1]==.12
    assert parts[2]['rings'][0]['radial'][1]==.12
    assert all(len(faceted(p['rings'])[1])==32 for p in parts)


def test_heading_and_tilt():
    p=beam(dict(timber(),heading=90,tilt=30))[1]
    assert p['center']==pytest.approx([.1,1.16*3**.5/2,.88])
    assert p['rotation']==[60,0,180]


@pytest.mark.parametrize('change',[{'width':1.2},{'tilt':True},{'length':float('nan')},
    {'splinters':[{'end':1,'offset':.9,'width':.3,'length':.2}]},
    {'splinters':[{'end':1,'offset':0,'width':.3,'length':.2}]*2}])
def test_invalid_geometry(change):
    with pytest.raises(ValueError): beam(dict(timber(),**change))


def test_compiler_and_duplicate():
    form={'contract':'A7_STATIC_TIMBER_FORM_V1','recipe':{'contract':'A7_VOLUMETRIC_V1','materials':{'wood':[100,80,60]},'parts':[]},'timbers':[timber()]}
    before=deepcopy(form)
    assert len(compile_form(form)['parts'])==3 and form==before
    form['timbers'].append(timber())
    with pytest.raises(ValueError,match='duplicate'): compile_form(form)
    form=before; form['timbers'][0]['material']='missing'
    with pytest.raises(ValueError,match='Unknown'): compile_form(form)
