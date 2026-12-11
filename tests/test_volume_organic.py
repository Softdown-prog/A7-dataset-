from copy import deepcopy
import unittest
from a7_dataset.volume_engine.volume_organic import fan, plate, compile_form
from a7_dataset.volume_engine.volume_faceted import faceted


def fan_spec():
    return {'id':'fan','material':'coral','base':[0,0,0],'heading':30,'spread':100,'stem':.2,'radius':.08,'lengths':[.8,1.2,1.4,1.1,.7],'bend':.13,'links':True}


def plate_spec():
    return {'id':'plate','material':'coral','center':[0,0,.2],'radii':[.6,.4,.08],'rotation':[0,0,20],'outline':[.9,.6,1,.8,.9,.7]}


class VolumeOrganicTests(unittest.TestCase):
    def test_fan_connected_and_deterministic(self):
        spec=fan_spec(); before=deepcopy(spec); parts=fan(spec)
        self.assertTrue(parts==fan(spec) and spec==before and len(parts)==10, "parts==fan(spec) and spec==before and len(parts)==10")
        self.assertTrue(all(p['points'][0]==parts[0]['points'][1] for p in parts[1:6]), "all(p['points'][0]==parts[0]['points'][1] for p in parts[1:6])")
        self.assertTrue(parts[6]['points']==[parts[1]['points'][1],parts[2]['points'][1]], "parts[6]['points']==[parts[1]['points'][1],parts[2]['points'][1]]")
        self.assertTrue(len(fan(dict(spec,links=False)))==6, "len(fan(dict(spec,links=False)))==6")
        self.assertTrue(parts[1]['points']!=fan(dict(spec,heading=90))[1]['points'], "parts[1]['points']!=fan(dict(spec,heading=90))[1]['points']")

    def test_bad_fan(self):
        for changes in [{'spread':0},{'lengths':[1,1]},{'radius':True},{'base':[20,20,20]},{'bend':float('nan')}]:
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError): fan(dict(fan_spec(),**changes))

    def test_plate_is_closed_and_shallow(self):
        p=plate(plate_spec()); v,f=faceted(p['rings'])
        self.assertTrue(p['kind']=='faceted' and len(v)==26 and len(f)==48, "p['kind']=='faceted' and len(v)==26 and len(f)==48")
        self.assertTrue(max(p['rings'][2]['radial'])==1, "max(p['rings'][2]['radial'])==1")
        with self.assertRaises(ValueError): plate(dict(plate_spec(),radii=[.6,.4,.3]))

    def test_compile_form_and_duplicate_budget(self):
        form={'contract':'A7_STATIC_ORGANIC_FORM_V1','recipe':{'contract':'A7_VOLUMETRIC_V1','materials':{'coral':[180,90,90]},'parts':[]},'fans':[fan_spec()],'plates':[plate_spec()]}
        before=deepcopy(form); result=compile_form(form)
        self.assertTrue(len(result['parts'])==11 and form==before and result==compile_form(form), "len(result['parts'])==11 and form==before and result==compile_form(form)")
        form['plates'].append(plate_spec())
        with self.assertRaisesRegex(ValueError, 'duplicate'): compile_form(form)
        form=before; form['fans'][0]['material']='missing'
        with self.assertRaisesRegex(ValueError, 'Unknown'): compile_form(form)
