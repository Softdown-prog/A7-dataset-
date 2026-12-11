from copy import deepcopy
import pytest
from a7_dataset.volume_engine.volume_branching import compile_form, expand


def fixture():
    tree = {'id':'coral','material':'pink','sides':8,'branches':[
        {'id':'root','parent':None,'attach':None,'points':[[0,0,0],[0,0,1],[0,0,2]],'radii':[.2,.15,.05]},
        {'id':'arm','parent':'root','attach':1,'points':[[0,0,1],[1,0,1.5]],'radii':[.12,.03]}]}
    return {'contract':'A7_STATIC_BRANCH_FORM_V1','recipe':{'contract':'A7_VOLUMETRIC_V1',
            'materials':{'pink':[180,90,90]},'camera':{'elevation':35,'span':4,'target':[0,0,1]},'parts':[]},'trees':[tree]}


def test_compile_deterministic_and_immutable():
    form=fixture(); before=deepcopy(form)
    r=compile_form(form)
    assert r==compile_form(form) and form==before
    assert [p['id'] for p in r['parts']]==['coral_root','coral_arm']
    assert r['parts'][0]['points'][1]==r['parts'][1]['points'][0]
    assert all(p['kind']=='tube' for p in r['parts'])


@pytest.mark.parametrize('field,value', [('parent','arm'),('attach',0),('radii',[.16,.03]),('points',[[0,0,1],[0,0,1]]),('radii',[.02,.1])])
def test_reject_invalid_attachment_or_taper(field,value):
    tree=fixture()['trees'][0]; tree['branches'][1][field]=value
    with pytest.raises(ValueError): expand(tree)


def test_reject_duplicate_and_unknown_material():
    form=fixture(); form['trees'].append(deepcopy(form['trees'][0]))
    with pytest.raises(ValueError,match='duplicate'): compile_form(form)
    form=fixture(); form['trees'][0]['material']='missing'
    with pytest.raises(ValueError,match='Unknown'): compile_form(form)
