import math
from copy import deepcopy
from math import dist
import unittest
from a7_dataset.volume_engine.volume_nautical import chain, coil, compile_form


def chain_spec():
    return {'id':'chain','material':'iron','start':[0,0,.3],'heading':30,'count':5,'radius':.2,'wire':.03}


def coil_spec():
    return {'id':'rope','material':'rope','center':[0,0,.1],'heading':0,'turns':2,'radius':.2,'pitch':.14,'wire':.03}


class VolumeNauticalTests(unittest.TestCase):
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

    def test_chain_alternates_and_preserves_spacing(self):
        spec=chain_spec(); before=deepcopy(spec); parts=chain(spec)
        self.assertTrue(parts==chain(spec) and spec==before and len(parts)==5, "parts==chain(spec) and spec==before and len(parts)==5")
        self.assertTrue([p['rotation'][0] for p in parts]==[0,90,0,90,0], "[p['rotation'][0] for p in parts]==[0,90,0,90,0]")
        self.assertTrue(all(p['rotation'][2]==30 and p['kind']=='torus' for p in parts), "all(p['rotation'][2]==30 and p['kind']=='torus' for p in parts)")
        for a, b in zip(parts, parts[1:]):
            self.assert_close(dist(a['center'], b['center']), .3)

    def test_coil_turns_and_radial_spacing(self):
        spec=coil_spec(); p=coil(spec)
        self.assertTrue(p==coil(spec) and len(p['points'])==33, "p==coil(spec) and len(p['points'])==33")
        self.assertTrue(p['points'][0]==[.2,0,.1], "p['points'][0]==[.2,0,.1]")
        self.assertTrue(p['points'][16]==[.34,0,.1] and p['points'][32]==[.48,0,.1], "p['points'][16]==[.34,0,.1] and p['points'][32]==[.48,0,.1]")
        self.assertTrue(min(dist(a,b) for a,b in zip(p['points'],p['points'][1:]))>0, "min(dist(a,b) for a,b in zip(p['points'],p['points'][1:]))>0")

    def test_invalid_chain(self):
        for change in [{'wire':.05},{'count':True},{'start':[20,20,0]},{'heading':float('nan')}]:
            with self.subTest(change=change):
                with self.assertRaises(ValueError): chain(dict(chain_spec(),**change))

    def test_invalid_coil(self):
        for change in [{'pitch':.08},{'turns':4},{'radius':.06}]:
            with self.subTest(change=change):
                with self.assertRaises(ValueError): coil(dict(coil_spec(),**change))

    def test_compile_and_reject_duplicates(self):
        form={'contract':'A7_STATIC_NAUTICAL_FORM_V1','recipe':{'contract':'A7_VOLUMETRIC_V1','materials':{'iron':[90,90,90],'rope':[100,80,60]},'parts':[]},'chains':[chain_spec()],'coils':[coil_spec()]}
        before=deepcopy(form)
        self.assertTrue(len(compile_form(form)['parts'])==6 and form==before, "len(compile_form(form)['parts'])==6 and form==before")
        form['coils'].append(coil_spec())
        with self.assertRaisesRegex(ValueError, 'duplicate'): compile_form(form)
        form=before; form['chains'][0]['material']='missing'
        with self.assertRaisesRegex(ValueError, 'Unknown'): compile_form(form)
