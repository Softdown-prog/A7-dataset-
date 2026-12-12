"""Presets expand into native appearance settings without changing geometry."""
import copy
import unittest

from a7_dataset import foundation_appearance_presets as presets
from a7_dataset import foundation_assembly as assembly
from a7_dataset import foundation_appearance_comparison as comparison
from a7_dataset.volume_engine.volumetric import mesh
from test_assembly_appearance import scene


class AppearancePresetsTests(unittest.TestCase):
    def test_catalog_valid_and_independent(self):
        catalog=presets.capabilities()
        self.assertEqual(catalog["contract"],"A7_FOUNDATION_APPEARANCE_PRESETS_V1")
        self.assertEqual(len(catalog["lighting"]),6)
        self.assertEqual(len(catalog["material"]),8)
        for kind in ("lighting","material"):
            self.assertEqual(len({p["id"] for p in catalog[kind]}),len(catalog[kind]))
        original=copy.deepcopy(catalog)
        catalog["material"][0]["values"]["roughness"]=0
        self.assertEqual(presets.capabilities(),original)
        self.assertEqual(assembly.capabilities()["presets"],original)

    def test_every_preset_preserves_mesh(self):
        catalog=presets.capabilities()
        plain=assembly.solve(scene())
        expected=mesh(plain["recipe"])
        for kind in ("lighting","material"):
            for preset in catalog[kind]:
                with self.subTest(kind=kind,preset=preset["id"]):
                    data=scene()
                    if kind=="lighting":
                        data["lighting"]=copy.deepcopy(preset["values"])
                    else:
                        data["parts"][0]["material_profile"]=copy.deepcopy(preset["values"])
                    result=assembly.solve(data)
                    self.assertEqual(mesh(result["recipe"]),expected)
                    self.assertEqual(result["metrics"],plain["metrics"])
                    expanded=result["recipe"]["lighting"] if kind=="lighting" else result["recipe"]["materialProfiles"]["surface_0"]
                    self.assertEqual(expanded,preset["values"])

    def test_expanded_preset_replay_comparison(self):
        catalog=presets.capabilities()
        data=scene()
        data["lighting"]=copy.deepcopy(catalog["lighting"][1]["values"])
        profile=copy.deepcopy(catalog["material"][-1]["values"])
        profile["emission"]=.65
        data["parts"][0]["material_profile"]=profile
        request={"source":data,"size":32,"supersample":1}
        before=copy.deepcopy(request)
        receipt=comparison.compare(request)
        self.assertEqual(receipt["applied"]["request"],before)
        self.assertEqual(receipt["applied"]["assembly"]["recipe"]["materialProfiles"]["surface_0"],profile)
        self.assertTrue(receipt["metrics"]["alpha_equal"])
        self.assertFalse(receipt["art_approved"])
        self.assertEqual(request,before)
