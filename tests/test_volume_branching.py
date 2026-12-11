from copy import deepcopy
import unittest
from a7_dataset.volume_engine.volume_branching import compile_form, expand


def fixture():
    tree = {'id':'coral','material':'pink','sides':8,'branches':[
        {'id':'root','parent':None,'attach':None,'points':[[0,0,0],[0,0,1],[0,0,2]],'radii':[.2,.15,.05]},
        {'id':'arm','parent':'root','attach':1,'points':[[0,0,1],[1,0,1.5]],'radii':[.12,.03]}]}
    return {'contract':'A7_STATIC_BRANCH_FORM_V1','recipe':{'contract':'A7_VOLUMETRIC_V1',
            'materials':{'pink':[180,90,90]},'camera':{'elevation':35,'span':4,'target':[0,0,1]},'parts':[]},'trees':[tree]}


class VolumeBranchingTests(unittest.TestCase):
    def test_compile_deterministic_and_immutable(self):
        form=fixture(); before=deepcopy(form)
        r=compile_form(form)
        self.assertTrue(r==compile_form(form) and form==before, "r==compile_form(form) and form==before")
        self.assertTrue([p['id'] for p in r['parts']]==['coral_root','coral_arm'], "[p['id'] for p in r['parts']]==['coral_root','coral_arm']")
        self.assertTrue(r['parts'][0]['points'][1]==r['parts'][1]['points'][0], "r['parts'][0]['points'][1]==r['parts'][1]['points'][0]")
        self.assertTrue(all(p['kind']=='tube' for p in r['parts']), "all(p['kind']=='tube' for p in r['parts'])")

    def test_reject_invalid_attachment_or_taper(self):
        for field,value in [('parent','arm'),('attach',0),('radii',[.16,.03]),('points',[[0,0,1],[0,0,1]]),('radii',[.02,.1])]:
            with self.subTest(field=field, value=value):
                tree=fixture()['trees'][0]; tree['branches'][1][field]=value
                with self.assertRaises(ValueError): expand(tree)

    def test_reject_duplicate_and_unknown_material(self):
        form=fixture(); form['trees'].append(deepcopy(form['trees'][0]))
        with self.assertRaisesRegex(ValueError, 'duplicate'): compile_form(form)
        form=fixture(); form['trees'][0]['material']='missing'
        with self.assertRaisesRegex(ValueError, 'Unknown'): compile_form(form)
