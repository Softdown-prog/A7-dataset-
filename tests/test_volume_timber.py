import math
from copy import deepcopy
import unittest
from a7_dataset.volume_engine.volume_timber import beam, compile_form
from a7_dataset.volume_engine.volume_faceted import faceted


def timber():
    return {'id':'plank','material':'wood','center':[0,0,.3],'length':2,'width':.4,'thickness':.1,
            'heading':0,'tilt':0,'splinters':[{'end':1,'offset':-.5,'width':.3,'length':.2},
                                             {'end':-1,'offset':.5,'width':.3,'length':.1}]}


class VolumeTimberTests(unittest.TestCase):
    def assert_close(self, actual, expected, *, rel_tol=1e-6, abs_tol=1e-12):
        """Match the original asymmetric numeric tolerance (relative to expected)."""
        if isinstance(expected, (tuple, list)):
            self.assertEqual(len(actual), len(expected))
            for index, (value, target) in enumerate(zip(actual, expected)):
                with self.subTest(index=index):
                    self.assert_close(value, target, rel_tol=rel_tol, abs_tol=abs_tol)
        else:
            self.assertTrue(math.isfinite(actual) and math.isfinite(expected)
                            and abs(actual - expected) <= max(abs_tol, rel_tol * abs(expected)),
                            f"{actual!r} != {expected!r} within original tolerance")

    def test_geometry_and_determinism(self):
        s=timber(); before=deepcopy(s); parts=beam(s)
        self.assertTrue(s==before and parts==beam(s) and len(parts)==3, "s==before and parts==beam(s) and len(parts)==3")
        self.assert_close(parts[1]['center'], [1.16,-.1,.3])
        self.assert_close(parts[2]['center'], [-1.08,.1,.3])
        self.assertTrue(parts[1]['rings'][1]['radial'][1]==.12, "parts[1]['rings'][1]['radial'][1]==.12")
        self.assertTrue(parts[2]['rings'][0]['radial'][1]==.12, "parts[2]['rings'][0]['radial'][1]==.12")
        self.assertTrue(all(len(faceted(p['rings'])[1])==32 for p in parts), "all(len(faceted(p['rings'])[1])==32 for p in parts)")

    def test_heading_and_tilt(self):
        p=beam(dict(timber(),heading=90,tilt=30))[1]
        self.assert_close(p['center'], [.1,1.16*3**.5/2,.88])
        self.assertTrue(p['rotation']==[60,0,180], "p['rotation']==[60,0,180]")

    def test_invalid_geometry(self):
        for change in [{'width':1.2},{'tilt':True},{'length':float('nan')},
            {'splinters':[{'end':1,'offset':.9,'width':.3,'length':.2}]},
            {'splinters':[{'end':1,'offset':0,'width':.3,'length':.2}]*2}]:
            with self.subTest(change=change):
                with self.assertRaises(ValueError): beam(dict(timber(),**change))

    def test_compiler_and_duplicate(self):
        form={'contract':'A7_STATIC_TIMBER_FORM_V1','recipe':{'contract':'A7_VOLUMETRIC_V1','materials':{'wood':[100,80,60]},'parts':[]},'timbers':[timber()]}
        before=deepcopy(form)
        self.assertTrue(len(compile_form(form)['parts'])==3 and form==before, "len(compile_form(form)['parts'])==3 and form==before")
        form['timbers'].append(timber())
        with self.assertRaisesRegex(ValueError, 'duplicate'): compile_form(form)
        form=before; form['timbers'][0]['material']='missing'
        with self.assertRaisesRegex(ValueError, 'Unknown'): compile_form(form)
