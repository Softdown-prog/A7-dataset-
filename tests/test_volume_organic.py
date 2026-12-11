from copy import deepcopy
import pytest
from a7_dataset.volume_engine.volume_organic import fan, plate, compile_form
from a7_dataset.volume_engine.volume_faceted import faceted


def fan_spec():
    return {'id':'fan','material':'coral','base':[0,0,0],'heading':30,'spread':100,'stem':.2,'radius':.08,'lengths':[.8,1.2,1.4,1.1,.7],'bend':.13,'links':True}


def plate_spec():
    return {'id':'plate','material':'coral','center':[0,0,.2],'radii':[.6,.4,.08],'rotation':[0,0,20],'outline':[.9,.6,1,.8,.9,.7]}


def test_fan_connected_and_deterministic():
    spec=fan_spec(); before=deepcopy(spec); parts=fan(spec)
    assert parts==fan(spec) and spec==before and len(parts)==10
    assert all(p['points'][0]==parts[0]['points'][1] for p in parts[1:6])
    assert parts[6]['points']==[parts[1]['points'][1],parts[2]['points'][1]]
    assert len(fan(dict(spec,links=False)))==6
    assert parts[1]['points']!=fan(dict(spec,heading=90))[1]['points']


@pytest.mark.parametrize('changes',[{'spread':0},{'lengths':[1,1]},{'radius':True},{'base':[20,20,20]},{'bend':float('nan')}])
def test_bad_fan(changes):
    with pytest.raises(ValueError): fan(dict(fan_spec(),**changes))


def test_plate_is_closed_and_shallow():
    p=plate(plate_spec()); v,f=faceted(p['rings'])
    assert p['kind']=='faceted' and len(v)==26 and len(f)==48
    assert max(p['rings'][2]['radial'])==1
    with pytest.raises(ValueError): plate(dict(plate_spec(),radii=[.6,.4,.3]))


def test_compile_form_and_duplicate_budget():
    form={'contract':'A7_STATIC_ORGANIC_FORM_V1','recipe':{'contract':'A7_VOLUMETRIC_V1','materials':{'coral':[180,90,90]},'parts':[]},'fans':[fan_spec()],'plates':[plate_spec()]}
    before=deepcopy(form); result=compile_form(form)
    assert len(result['parts'])==11 and form==before and result==compile_form(form)
    form['plates'].append(plate_spec())
    with pytest.raises(ValueError,match='duplicate'): compile_form(form)
    form=before; form['fans'][0]['material']='missing'
    with pytest.raises(ValueError,match='Unknown'): compile_form(form)
